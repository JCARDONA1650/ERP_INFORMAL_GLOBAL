"""Manager que filtra por la empresa activa."""
from django.db import models

from .context import current_company


class TenantQuerySet(models.QuerySet):
    def for_company(self, company):
        return self.filter(company=company)


class TenantManager(models.Manager.from_queryset(TenantQuerySet)):
    """Filtra automáticamente por la empresa activa de la petición.

    Sin empresa activa devuelve **todo**, a propósito: la consola, las migraciones,
    los comandos programados y el panel de Super Admin trabajan entre empresas, y
    un manager que devolviera `none()` los rompería en silencio, que es peor.

    El aislamiento real de la API se apoya en tres capas, no en este manager:

    1. `TenantMiddleware` fija la empresa en **toda** ruta `/api/t/<empresa>/…`;
       si el slug no existe, la petición ni siquiera llega a la vista.
    2. El permiso de pertenencia (`api.permissions`) exige que el usuario tenga
       una membresía activa en esa empresa.
    3. Una prueba de aislamiento por endpoint (`api/tests_isolation.py`).

    Para saltarse el filtro de forma explícita y visible en la revisión del código:
    `Modelo.objects.all_tenants()`.
    """

    def get_queryset(self):
        queryset = super().get_queryset()
        company = current_company()
        return queryset.filter(company=company) if company is not None else queryset

    def all_tenants(self) -> TenantQuerySet:
        """Todas las empresas, sin filtrar. Solo para Super Admin, comandos y migraciones."""
        return super().get_queryset()
