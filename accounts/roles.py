"""Roles del sistema, siempre dentro de una empresa.

El Empleado no tiene usuario (marca con QR) y el Super Admin es el superusuario
de Django, que no pertenece a ninguna empresa en concreto.

Los demás roles viven en `tenants.Membership` y **no** en grupos de Django: un
grupo es global y diría que alguien es Administrador en todas las empresas a la
vez. La empresa se toma de la petición en curso (`tenants.context`), de modo que
las vistas y los permisos siguen preguntando `user_has_role(user, ADMINISTRADOR)`
sin tener que pasarla a mano.
"""
from tenants.context import current_company
from tenants.models import ROLE_ADMINISTRADOR, ROLE_RRHH, ROLE_SUPERVISOR, Membership

SUPERVISOR = ROLE_SUPERVISOR
ADMINISTRADOR = ROLE_ADMINISTRADOR
RRHH = ROLE_RRHH

ROLE_NAMES = (SUPERVISOR, ADMINISTRADOR, RRHH)

SUPER_ADMIN = "SuperAdmin"


def _resolve(company):
    return company if company is not None else current_company()


def user_has_role(user, *roles, company=None) -> bool:
    """¿El usuario tiene alguno de esos roles en la empresa activa?

    El superusuario (Super Admin) pasa siempre: es el acceso de soporte.
    """
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    company = _resolve(company)
    if company is None or not roles:
        return False
    return Membership.objects.filter(
        user=user, company=company, active=True, role__in=roles
    ).exists()


def roles_of(user, company=None) -> list[str]:
    """Roles efectivos del usuario en la empresa (el superusuario añade SuperAdmin)."""
    if not getattr(user, "is_authenticated", False):
        return []
    company = _resolve(company)
    names = (
        set(
            Membership.objects.filter(user=user, company=company, active=True).values_list(
                "role", flat=True
            )
        )
        if company is not None
        else set()
    )
    roles = sorted(names)
    return [SUPER_ADMIN, *roles] if user.is_superuser else roles


def assign_role(user, role: str, company=None) -> Membership:
    """Da al usuario ese rol en la empresa (sustituye el que tuviera allí)."""
    if role not in ROLE_NAMES:
        raise ValueError(f"Rol desconocido: {role}")
    company = _resolve(company)
    if company is None:
        raise ValueError("No hay empresa activa: indica a qué empresa pertenece el rol.")
    membership, _ = Membership.objects.update_or_create(
        user=user, company=company, defaults={"role": role, "active": True}
    )
    return membership
