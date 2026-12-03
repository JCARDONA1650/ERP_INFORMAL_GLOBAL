from rest_framework.permissions import BasePermission

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR, user_has_role
from tenants.services import is_member


def company_of(request):
    """Empresa de la petición (la fija `TenantMiddleware` desde el slug de la URL)."""
    return getattr(request, "company", None)


class IsCompanyMember(BasePermission):
    """Exige que el usuario pertenezca a la empresa del slug.

    Es la comprobación que el middleware no puede hacer: cuando este corre, el JWT
    todavía no se ha validado. Sin ella, cualquier usuario autenticado de cualquier
    empresa podría operar en otra con solo cambiar el slug de la URL.
    """

    message = "No perteneces a esta empresa."

    def has_permission(self, request, view):
        return is_member(request.user, company_of(request))


class HasAnyRole(BasePermission):
    """Base: tener alguno de `allowed_roles` en la empresa de la URL.

    No hace falta comprobar la pertenencia aparte: el rol se busca en la membresía
    de **esa** empresa, así que tenerlo implica pertenecer. Una consulta, no dos.
    """

    allowed_roles: tuple[str, ...] = ()
    message = "No tienes permisos para realizar esta acción."

    def has_permission(self, request, view):
        return user_has_role(request.user, *self.allowed_roles, company=company_of(request))


class IsSupervisor(HasAnyRole):
    allowed_roles = (SUPERVISOR,)


class IsAdministrador(HasAnyRole):
    allowed_roles = (ADMINISTRADOR,)


class IsRRHH(HasAnyRole):
    allowed_roles = (RRHH,)


class IsBackoffice(HasAnyRole):
    """Administrador o RRHH."""

    allowed_roles = (ADMINISTRADOR, RRHH)


class BackofficeWriteSupervisorRead(BasePermission):
    """Administrador/RRHH: lectura y escritura. Supervisor: solo lectura."""

    message = "No tienes permisos para realizar esta acción."

    def has_permission(self, request, view):
        company = company_of(request)
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return user_has_role(
                request.user, ADMINISTRADOR, RRHH, SUPERVISOR, company=company
            )
        return user_has_role(request.user, ADMINISTRADOR, RRHH, company=company)
