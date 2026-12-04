"""Novedades de nómina: incapacidades, licencias, vacaciones y ausencias.

Las registra el área de nómina. Son las que explican por qué un mes se paga
distinto, así que el periodo las toma al liquidar.
"""
from rest_framework import mixins, serializers, viewsets

from payroll.novelties import NOVELTY_CHOICES, PORCENTAJE_POR_DEFECTO, PayrollNovelty
from workers.models import Employee

from .fields import CompanyScopedPrimaryKeyRelatedField
from .permissions import IsBackoffice


class NoveltySerializer(serializers.ModelSerializer):
    employee = CompanyScopedPrimaryKeyRelatedField(queryset=Employee.objects.all())
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    days = serializers.IntegerField(read_only=True)
    # Si no se indica, se usa el porcentaje que marca la ley para ese tipo.
    percentage = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, allow_null=True
    )

    class Meta:
        model = PayrollNovelty
        fields = [
            "id", "employee", "employee_name", "kind", "kind_display",
            "start_date", "end_date", "days", "percentage", "notes", "created_at",
        ]
        read_only_fields = ["id", "employee_name", "kind_display", "days", "created_at"]

    def validate(self, attrs):
        inicio = attrs.get("start_date", getattr(self.instance, "start_date", None))
        fin = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if inicio and fin and fin < inicio:
            raise serializers.ValidationError(
                {"end_date": "La fecha final no puede ser menor que la inicial."}
            )
        if attrs.get("percentage") is None:
            attrs["percentage"] = PORCENTAJE_POR_DEFECTO.get(attrs.get("kind"))
        return attrs


class NoveltyViewSet(viewsets.ModelViewSet):
    """Novedades de la empresa. Las gestiona Administración o Recursos Humanos."""

    serializer_class = NoveltySerializer
    permission_classes = [IsBackoffice]

    def get_queryset(self):
        qs = PayrollNovelty.objects.select_related("employee")
        params = self.request.query_params
        if (empleado := params.get("employee", "")).isdigit():
            qs = qs.filter(employee_id=empleado)
        if tipo := params.get("kind"):
            qs = qs.filter(kind=tipo)
        # Las que se cruzan con un rango: es como se revisan al liquidar.
        if desde := params.get("from"):
            qs = qs.filter(end_date__gte=desde)
        if hasta := params.get("to"):
            qs = qs.filter(start_date__lte=hasta)
        return qs.order_by("-start_date", "-id")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @property
    def kinds(self):
        return NOVELTY_CHOICES
