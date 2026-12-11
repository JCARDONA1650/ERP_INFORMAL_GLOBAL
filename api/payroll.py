from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from billing.services import assert_regime_allowed, check_payrolls_in_month
from payroll.models import (
    REGIME_INFORMAL,
    PayrollLine,
    PayrollLineConcept,
    PayrollPeriod,
    regimenes_en_conflicto,
)
from payroll.services import (
    cruces_de_periodo,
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
        self._sin_repetir(attrs)
        self._sin_solape(attrs)
        return attrs

    @staticmethod
    def _sin_solape(attrs) -> None:
        """Dos liquidaciones que se pisan y cubren a la misma gente.

        Una de «todos los proyectos» y otra de una obra, con las mismas fechas,
        meten al mismo trabajador en las dos y cada una le paga la prestación
        entera. No lo avisaba nadie: quedaban dos papeles diciendo que se le
        pagó la prima, y quien liquida puede pagar las dos.

        Se bloquea solo cuando **no puede ser legítimo**: cuando una de las dos
        abarca todos los proyectos, o cuando son del mismo proyecto. Dos obras
        distintas sí se liquidan por separado a propósito, y ese caso lo avisa
        el cálculo si comparten a alguien.
        """
        start, end = attrs.get("start_date"), attrs.get("end_date")
        regime = attrs.get("regime") or REGIME_INFORMAL
        if not (start and end):
            return
        project = attrs.get("project")
        solapados = PayrollPeriod.objects.filter(
            regime__in=regimenes_en_conflicto(regime),
            start_date__lte=end,
            end_date__gte=start,
        # Si hay varios, se nombra primero el cerrado: es el que no se puede
        # quitar de en medio, así que es la verdad más útil («CLOSED» ordena
        # antes que «OPEN»).
        ).order_by("status", "-start_date")
        if project is not None:
            solapados = solapados.filter(Q(project__isnull=True) | Q(project=project))
        otro = solapados.first()
        if otro is None:
            return
        alcance = f"la obra «{otro.project.name}»" if otro.project_id else "todos los proyectos"
        # Una cerrada no se puede borrar —es el soporte de un pago—, así que
        # mandar a borrarla sería mandar a hacer algo que no se puede.
        salida = (
            "Está cerrada: si hay que rehacerla, reábrela."
            if not otro.is_open
            else "Usa esa, o bórrala antes si estaba mal."
        )
        raise serializers.ValidationError(
            f"Se cruza con la liquidación de «{otro.get_regime_display()}» "
            f"del {otro.start_date:%d/%m/%Y} al {otro.end_date:%d/%m/%Y} para {alcance}: "
            f"las dos cubrirían a la misma gente y cada una pagaría entero. {salida}"
        )

    @staticmethod
    def _sin_repetir(attrs) -> None:
        """Ya existe esa liquidación, dicho como lo diría una persona.

        El choque lo cazaba la restricción de la base y la respuesta decía «No
        se cumple la restricción "uniq_period_all_projects"», que no le dice
        nada a quien está creando una nómina. Casi siempre es el mismo periodo
        que ya está en la lista: lo que hace falta es que lo abra, no otro.
        """
        start, end = attrs.get("start_date"), attrs.get("end_date")
        # El régimen puede no venir: lo pone el modelo por defecto, y la
        # restricción de la base cuenta con el valor final, no con el que se
        # tecleó. Sin esto, el choque más común —el informal— seguía saliendo
        # con el nombre de la restricción.
        regime = attrs.get("regime") or REGIME_INFORMAL
        if not (start and end):
            return
        project = attrs.get("project")
        existente = PayrollPeriod.objects.filter(
            start_date=start, end_date=end, regime=regime, project=project
        ).first()
        if existente is None:
            return
        alcance = f"la obra «{project.name}»" if project else "todos los proyectos"
        raise serializers.ValidationError(
            f"Ya hay una liquidación de «{existente.get_regime_display()}» "
            f"del {start:%d/%m/%Y} al {end:%d/%m/%Y} para {alcance}. "
            "Ábrela en vez de crear otra."
        )


class PayrollPeriodDetailSerializer(PayrollPeriodSerializer):
    lines = PayrollLineSerializer(many=True, read_only=True)

    def to_representation(self, period):
        datos = super().to_representation(period)
        # El cruce con otra liquidación se consulta aquí, al mostrar, y no se
        # guarda en la línea: no es un resultado del cálculo, es una relación
        # entre dos periodos que cambia cuando aparece o desaparece el otro.
        avisos = cruces_de_periodo(period, (line.employee_id for line in period.lines.all()))
        if not avisos:
            return datos
        for linea, fila in zip(period.lines.all(), datos.get("lines", []), strict=False):
            aviso = avisos.get(linea.employee_id)
            if aviso:
                fila["warnings"] = [*fila["warnings"], aviso]
        return datos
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
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Periodos de nómina. Solo Admin/RRHH; el cierre y el borrado, solo Administrador.

    Un periodo **cerrado** no se borra nunca: es el papel que dice lo que se
    pagó, y tiene gastos colgando en Finanzas. Uno **abierto** sí, porque no
    es más que un cálculo en borrador y crear uno con el régimen o las fechas
    equivocadas es fácil. Sin esto se quedaba ahí para siempre.
    """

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

    def get_permissions(self):
        # Borrar es del Administrador, como cerrar y reabrir.
        if self.action == "destroy":
            return [IsAdministrador()]
        return super().get_permissions()

    def destroy(self, request, *args, **kwargs):
        period = self.get_object()
        if not period.is_open:
            return Response(
                {
                    "detail": "Un periodo cerrado no se borra: es el soporte de lo que se "
                    "pagó. Si hay que rehacerlo, reábrelo."
                },
                status=status.HTTP_409_CONFLICT,
            )
        period.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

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
