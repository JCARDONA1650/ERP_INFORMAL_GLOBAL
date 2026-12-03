from django.contrib.auth import get_user_model
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from billing.services import check_limit
from tenants.models import Membership
from accounts.user_admin import (
    UserAdminError,
    assignable_roles,
    can_manage,
    change_own_password,
    create_user,
    must_change_password,
    reset_password,
    update_user,
    user_role,
)

from .permissions import IsAdministrador, IsBackoffice

User = get_user_model()


class SupervisorListView(APIView):
    """Supervisores de esta empresa, para asignarlos a sus proyectos."""

    permission_classes = [IsBackoffice]

    def get(self, request):
        users = (
            get_user_model()
            .objects.filter(
                is_active=True,
                memberships__company=request.company,
                memberships__role=SUPERVISOR,
                memberships__active=True,
            )
            .distinct()
            .order_by("first_name", "last_name", "username")
        )
        return Response(
            [
                {"id": u.pk, "username": u.get_username(), "full_name": u.get_full_name() or u.get_username()}
                for u in users
            ]
        )


# ───────────────── Gestión de usuarios (Administrador) ─────────────────
def members_of(company):
    """Usuarios con membresía en la empresa (activa o suspendida)."""
    return (
        User.objects.filter(memberships__company=company)
        .distinct()
        .prefetch_related("profile", "memberships")
        .order_by("username")
    )


def _membership(user, company):
    for membership in user.memberships.all():
        if membership.company_id == company.pk:
            return membership
    return None


def _row(actor, u, company) -> dict:
    membership = _membership(u, company)
    return {
        "id": u.pk,
        "username": u.get_username(),
        "first_name": u.first_name,
        "last_name": u.last_name,
        "email": u.email,
        "role": "SuperAdmin" if u.is_superuser else (membership.role if membership else None),
        # Dentro de la empresa, "activo" es el estado de la membresía: una persona
        # puede estar suspendida aquí y seguir trabajando en otra empresa.
        "is_active": u.is_active and (membership.active if membership else False),
        "must_change_password": must_change_password(u),
        "can_manage": can_manage(actor, u) and u.pk != actor.pk,
    }


class UserWriteSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150, required=False)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    role = serializers.CharField(required=False)
    is_active = serializers.BooleanField(required=False)


def _fail(exc: UserAdminError) -> Response:
    return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


# Cada rol consume su propio cupo del plan.
LIMIT_BY_ROLE = {
    ADMINISTRADOR: "max_admins",
    RRHH: "max_hr_users",
    SUPERVISOR: "max_supervisors",
}


def check_role_limit(company, role: str) -> None:
    limite = LIMIT_BY_ROLE.get(role)
    if limite:
        check_limit(company, limite)


class UserListCreateView(APIView):
    permission_classes = [IsAdministrador]

    def get(self, request):
        users = members_of(request.company)
        data = [
            _row(request.user, u, request.company)
            for u in users
            if request.user.is_superuser or not u.is_superuser
        ]
        return Response({"roles": list(assignable_roles(request.user)), "results": data})

    def post(self, request):
        s = UserWriteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        check_role_limit(request.company, d.get("role", ""))
        try:
            user, temp = create_user(
                request.user, username=d.get("username", ""), role=d.get("role", ""),
                first_name=d.get("first_name", ""), last_name=d.get("last_name", ""),
                email=d.get("email", ""),
            )
        except UserAdminError as exc:
            return _fail(exc)
        # La contraseña temporal se muestra una sola vez; no se guarda en claro.
        return Response(
            {**_row(request.user, user, request.company), "temp_password": temp},
            status=status.HTTP_201_CREATED,
        )


class UserDetailView(APIView):
    permission_classes = [IsAdministrador]

    def _target(self, request, pk):
        """Solo usuarios de esta empresa: un Administrador no toca los de otra."""
        return members_of(request.company).filter(pk=pk).first()

    def patch(self, request, pk):
        target = self._target(request, pk)
        if target is None or (target.is_superuser and not request.user.is_superuser):
            return Response({"detail": "No encontrado."}, status=status.HTTP_404_NOT_FOUND)
        s = UserWriteSerializer(data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        # Cambiar de rol o reactivar a alguien consume cupo del rol de destino.
        rol_nuevo = d.get("role")
        membresia = _membership(target, request.company)
        if rol_nuevo and membresia and rol_nuevo != membresia.role:
            check_role_limit(request.company, rol_nuevo)
        if d.get("is_active") and membresia and not membresia.active:
            check_role_limit(request.company, rol_nuevo or membresia.role)
        try:
            update_user(
                request.user, target, role=d.get("role"), is_active=d.get("is_active"),
                first_name=d.get("first_name"), last_name=d.get("last_name"), email=d.get("email"),
            )
        except UserAdminError as exc:
            return _fail(exc)
        target.refresh_from_db()
        return Response(_row(request.user, target, request.company))


class UserResetPasswordView(APIView):
    permission_classes = [IsAdministrador]

    def post(self, request, pk):
        target = members_of(request.company).filter(pk=pk).first()
        if target is None or (target.is_superuser and not request.user.is_superuser):
            return Response({"detail": "No encontrado."}, status=status.HTTP_404_NOT_FOUND)
        try:
            temp = reset_password(request.user, target)
        except UserAdminError as exc:
            return _fail(exc)
        return Response({"temp_password": temp})


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)


class ChangePasswordView(APIView):
    """Cambio de contraseña propio (también para salir del estado de contraseña temporal)."""

    def post(self, request):
        s = ChangePasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            change_own_password(request.user, s.validated_data["current_password"], s.validated_data["new_password"])
        except UserAdminError as exc:
            return _fail(exc)
        return Response({"detail": "Contraseña actualizada."})
