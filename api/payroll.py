from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.shortcuts import get_object_or_404
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from billing.services import assert_regime_allowed, check_payrolls_in_month
from payroll.models import REGIME_INFORMAL, PayrollLine, PayrollLineConcept, PayrollPeriod
from payroll.services import (
    PayrollError,
    BelowMinimumWage,
    close_period,
    recalculate_period,
    reopen_period,
    set_adjustment,
)
from projects.models import Project

from .fields import CompanyScopedPrimaryKeyRelatedField
from .permissions import IsAdministrador, IsBackoffice


class LineConceptSerializer(serializers.ModelSerializer):
    """Una partida del cálculo: es lo que hace explicable el pago."""

    code = serializers.CharField(source="concept.code", read_only=True)
    name = serializers.CharField(source="concept.name", read_only=True)
    kind = serializers.CharField(source="concept.kind", read_only=True)

    class Meta:
        model = PayrollLineConcept
        fields = ["id", "code", "name", "kind", "quantity", "rate", "amount", "detail"]
        read_only_fields = fields


class PayrollLineSerializer(serializers.ModelSerializer):
    employee = serializers.SerializerMethodField()
    hours = serializers.CharField(source="hours_hhmm", read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    employer_cost = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    concepts = LineConceptSerializer(many=True, read_only=True)

    class Meta:
        model = PayrollLine
        fields = [
            "id", "employee", "minutes", "hours", "days", "hourly_rate",
            "currency", "base_amount", "adjustment", "notes", "total",
            "earnings_amount", "deductions_amount", "employer_amount",
            "provisions_amount", "employer_cost",
            "warnings", "below_minimum", "concepts",
        ]
        read_only_fields = fields

    def get_employee(self, line):
        e = line.employee
        return {"id": e.pk, "full_name": e.full_name, "document_id": e.document_id}


class PayrollPeriodSerializer(serializers.ModelSerializer):
    project = CompanyScopedPrimaryKeyRelatedField(
        queryset=Project.objects.all(), required=False, allow_null=True
    )
    project_name = serializers.CharField(source="project.name", read_only=True, default=None)
    closed_by = serializers.SlugRelatedField(slug_field="username", read_only=True)
    # Lo que de verdad va a pasar al cerrar, ya resuelto el "según el régimen".
    charges_finance = serializers.BooleanField(read_only=True)
    is_benefit_settlement = serializers.BooleanField(read_only=True)

    class Meta:
        model = PayrollPeriod
        fields = [
            "id", "start_date", "end_date", "project", "project_name",
            "regime", "status", "posts_expense", "charges_finance",
            "is_benefit_settlement", "created_at", "closed_at", "closed_by",
        ]
        read_only_fields = [
            "id", "status", "charges_finance", "is_benefit_settlement",
            "created_at", "closed_at", "closed_by",
        ]
        # La unicidad (incluido "todos los proyectos") la valida el modelo y la API la
        # devuelve como 400; el validador automático de DRF exigiría `project`.
        validators: list = []

    def validate(self, attrs):
        start, end = attrs.get("start_date"), attrs.get("end_date")
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "La fecha final no puede ser menor que la inicial."})
        return attrs


class PayrollPeriodDetailSerializer(PayrollPeriodSerializer):
    lines = PayrollLineSerializer(many=True, read_only=True)
    totals = serializers.SerializerMethodField()

    class Meta(PayrollPeriodSerializer.Meta):
        fields = PayrollPeriodSerializer.Meta.fields + ["lines", "totals"]
        read_only_fields = fields

    def get_totals(self, period) -> dict:
        """Total a pagar por moneda (sin conversión)."""
        totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for line in period.lines.all():
            totals[line.currency] += line.total
        return {cur: str(amount) for cur, amount in totals.items()}


class AdjustmentSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    reason = serializers.CharField(max_length=200, allow_blank=True)


class PayrollPeriodViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Periodos de nómina. Sin borrado. Solo Admin/RRHH; el cierre, solo Administrador."""

    permission_classes = [IsBackoffice]

    def get_queryset(self):
        qs = PayrollPeriod.objects.select_related("project", "closed_by")
        if self.action == "retrieve":
            qs = qs.prefetch_related("lines__employee", "lines__concepts__concept")
        p = self.request.query_params
        if (st := p.get("status")) in ("OPEN", "CLOSED"):
            qs = qs.filter(status=st)
        if regime := p.get("regime"):
            qs = qs.filter(regime=regime)
        if project := p.get("project"):
            qs = qs.filter(project_id=project) if project.isdigit() else qs.none()
        if month := p.get("month"):  # AAAA-MM: periodos que se cruzan con ese mes
            try:
                first = date.fromisoformat(f"{month}-01")
            except ValueError as exc:
                raise serializers.ValidationError({"detail": "month debe tener formato AAAA-MM."}) from exc
            last = (first.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
            qs = qs.filter(start_date__lte=last, end_date__gte=first)
        return qs.order_by("-start_date", "-id")

    def get_serializer_class(self):
        if self.action == "retrieve":
            return PayrollPeriodDetailSerializer
        return PayrollPeriodSerializer

    def perform_create(self, serializer):
        company = self.request.company
        regime = serializer.validated_data.get("regime") or REGIME_INFORMAL
        # Las liquidaciones de prestaciones no gastan cupo de nóminas del mes.
        check_payrolls_in_month(company, serializer.validated_data["start_date"], regime)
        # El modo de liquidación tiene que estar incluido en el plan contratado.
        assert_regime_allowed(company, regime)
        serializer.save(created_by=self.request.user)

    def _detail(self, period):
        fresh = (
            self.get_queryset()
            .prefetch_related("lines__employee", "lines__concepts__concept")
            .get(pk=period.pk)
        )
        return Response(PayrollPeriodDetailSerializer(fresh).data)

    @action(detail=True, methods=["post"])
    def recalculate(self, request, pk=None):
        period = self.get_object()
        try:
            recalculate_period(period, request.user)
        except PayrollError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        return self._detail(period)

    @action(detail=True, methods=["post"], permission_classes=[IsAdministrador])
    def close(self, request, pk=None):
        """Cierra el periodo. Si hay salarios bajo el mínimo, pide confirmarlo.

        No es un permiso que falta ni un tope de plan: es una decisión que
        alguien tiene que tomar con nombre y apellido. Por eso 409 con la lista
        de quiénes son, y el reintento con `confirm_below_minimum`.
        """
        period = self.get_object()
        confirmado = bool(request.data.get("confirm_below_minimum"))
        try:
            close_period(period, request.user, allow_below_minimum=confirmado)
        except BelowMinimumWage as exc:
            return Response(
                {
                    "code": "below_minimum_wage",
                    "detail": str(exc),
                    "employees": exc.nombres,
                },
                status=status.HTTP_409_CONFLICT,
            )
        except PayrollError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        return self._detail(period)

    @action(detail=True, methods=["post"], permission_classes=[IsAdministrador])
    def reopen(self, request, pk=None):
        """Reabre un periodo cerrado por error: borra los gastos que generó en Finanzas."""
        period = self.get_object()
        try:
            reopen_period(period, request.user)
        except PayrollError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        return self._detail(period)


class PayrollLineAdjustView(APIView):
    """Ajuste (+/-) de una línea de nómina. Exige motivo y periodo abierto."""

    permission_classes = [IsBackoffice]

    def post(self, request, pk):
        line = get_object_or_404(PayrollLine.objects.select_related("period", "employee"), pk=pk)
        serializer = AdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            line = set_adjustment(
                line,
                serializer.validated_data["amount"],
                serializer.validated_data["reason"],
                request.user,
            )
        except PayrollError as exc:
            code = status.HTTP_409_CONFLICT if "cerrado" in str(exc) else status.HTTP_400_BAD_REQUEST
            return Response({"detail": str(exc)}, status=code)
        return Response(PayrollLineSerializer(line).data)
