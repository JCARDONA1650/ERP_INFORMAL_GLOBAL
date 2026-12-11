"""Dotación desde la API.

El Supervisor entrega: es el que está en la obra con la caja de botas delante.
Lo que no hace es ver importes —una entrega no los tiene— ni tocar a gente de
otra obra.
"""
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR, user_has_role
from projects.models import Project
from projects.services import projects_for
from purchases.ppe import CICLO_DIAS, PpeDelivery, pendientes
from workers.models import Employee

from .fields import CompanyScopedPrimaryKeyRelatedField
from .permissions import HasAnyRole, company_of


def _backoffice(request) -> bool:
    return user_has_role(request.user, ADMINISTRADOR, RRHH, company=company_of(request))


class PpeDeliverySerializer(serializers.ModelSerializer):
    employee = CompanyScopedPrimaryKeyRelatedField(queryset=Employee.objects.all())
    project = CompanyScopedPrimaryKeyRelatedField(
        queryset=Project.objects.all(), required=False, allow_null=True
    )

    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True, default="")

    class Meta:
        model = PpeDelivery
        fields = [
            "id", "employee", "employee_name", "item", "size", "quantity",
            "delivered_on", "project", "project_name", "signed", "notes", "created_at",
        ]
        read_only_fields = ["id", "employee_name", "project_name", "created_at"]
        validators: list = []

    def validate_item(self, value: str) -> str:
        limpio = " ".join((value or "").strip().split())
        if not limpio:
            raise serializers.ValidationError("Hay que decir qué se entregó.")
        return limpio


class PuedeEntregarDotacion(HasAnyRole):
    """Administrador, RRHH y Supervisor. El Supervisor, solo en su obra."""

    allowed_roles = (ADMINISTRADOR, RRHH, SUPERVISOR)


class PpeDeliveryViewSet(viewsets.ModelViewSet):
    """Quién tiene qué, de qué talla y desde cuándo."""

    serializer_class = PpeDeliverySerializer
    permission_classes = [PuedeEntregarDotacion]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = PpeDelivery.objects.select_related("employee", "project")
        if not _backoffice(self.request):
            qs = qs.filter(project__in=projects_for(self.request.user))

        p = self.request.query_params
        if empleado := p.get("employee"):
            qs = qs.filter(employee_id=empleado) if empleado.isdigit() else qs.none()
        if obra := p.get("project"):
            qs = qs.filter(project_id=obra) if obra.isdigit() else qs.none()
        if desde := p.get("from"):
            qs = qs.filter(delivered_on__gte=desde)
        if hasta := p.get("to"):
            qs = qs.filter(delivered_on__lte=hasta)
        return qs.order_by("-delivered_on", "-id")

    def perform_create(self, serializer):
        self._solo_su_obra(serializer.validated_data)
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        self._solo_su_obra(serializer.validated_data)
        serializer.save()

    def _solo_su_obra(self, datos) -> None:
        """Un Supervisor entrega en su obra y a la gente de su obra."""
        if _backoffice(self.request):
            return
        suyas = set(projects_for(self.request.user).values_list("id", flat=True))
        obra = datos.get("project")
        trabajador = datos.get("employee")
        destino = obra.pk if obra else (
            trabajador.projects.values_list("id", flat=True).first() if trabajador else None
        )
        if destino not in suyas:
            raise serializers.ValidationError(
                {"employee": "Solo puedes entregar dotación en las obras que llevas."}
            )

    @action(detail=False, methods=["get"], url_path="pending")
    def pending(self, request):
        """A quién hace rato que no se le entrega nada.

        En Colombia la dotación va tres veces al año para quien gana hasta dos
        salarios mínimos (artículo 230 del CST). Aquí solo se cuentan los días
        desde la última entrega: a quién le corresponde lo sabe quien entrega.
        """
        dias = request.query_params.get("days", "")
        try:
            dias = int(dias) if dias else CICLO_DIAS
        except ValueError:
            raise serializers.ValidationError({"days": "Escribe un número de días."})

        filas = pendientes(dias)
        if not _backoffice(request):
            suyos = set(
                Employee.objects.filter(projects__in=projects_for(request.user))
                .values_list("id", flat=True)
            )
            filas = [f for f in filas if f["employee"] in suyos]
        return Response({"days": dias, "workers": filas})
