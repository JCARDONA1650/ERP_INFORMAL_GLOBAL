"""Empresa activa durante la petición en curso.

Se guarda en un `ContextVar` para que los managers de dominio puedan filtrar por
empresa sin que cada consulta tenga que pasarla a mano. Lo fija `TenantMiddleware`
en las rutas `/api/t/<empresa>/…` y lo limpia siempre, incluso si la vista falla.

Fuera de una petición (consola, migraciones, comandos, panel de Super Admin) no hay
empresa activa: ver `tenants.managers.TenantManager` para saber qué implica.
"""
import contextvars
from contextlib import contextmanager

_current_company = contextvars.ContextVar("current_company", default=None)


def current_company():
    """Empresa activa, o None si no hay ninguna."""
    return _current_company.get()


def set_current_company(company):
    """Fija la empresa activa y devuelve el token para restaurarla."""
    return _current_company.set(company)


def reset_current_company(token) -> None:
    _current_company.reset(token)


@contextmanager
def tenant_context(company):
    """Ejecuta un bloque con `company` como empresa activa.

    Útil en comandos, tareas programadas y pruebas:

        with tenant_context(empresa):
            Employee.objects.count()   # solo los de esa empresa
    """
    token = set_current_company(company)
    try:
        yield company
    finally:
        reset_current_company(token)
