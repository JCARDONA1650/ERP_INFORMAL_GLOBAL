"""Consultas sobre empresas y membresías."""
from .models import Company, Membership


def membership_of(user, company) -> Membership | None:
    """Membresía activa del usuario en la empresa, o None."""
    if user is None or not getattr(user, "is_authenticated", False) or company is None:
        return None
    return Membership.objects.filter(user=user, company=company, active=True).first()


def is_member(user, company) -> bool:
    """¿El usuario puede operar en esta empresa? El Super Admin siempre puede."""
    if user is None or not getattr(user, "is_authenticated", False) or company is None:
        return False
    if user.is_superuser:
        return True
    return Membership.objects.filter(user=user, company=company, active=True).exists()


def role_in(user, company) -> str | None:
    """Rol del usuario en la empresa. None si no pertenece."""
    membership = membership_of(user, company)
    return membership.role if membership else None


def companies_for(user):
    """Empresas activas a las que el usuario puede entrar (todas si es Super Admin)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return Company.objects.none()
    if user.is_superuser:
        return Company.objects.filter(active=True)
    return Company.objects.filter(
        active=True, memberships__user=user, memberships__active=True
    ).distinct()


def set_role(user, company, role: str) -> Membership:
    """Crea o actualiza la membresía del usuario en la empresa."""
    membership, _ = Membership.objects.update_or_create(
        user=user, company=company, defaults={"role": role, "active": True}
    )
    return membership
