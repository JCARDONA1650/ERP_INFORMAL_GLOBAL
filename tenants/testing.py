"""Apoyo para escribir pruebas dentro de una empresa.

Todo dato de negocio pertenece a una empresa, así que una prueba que cree un
proyecto o un trabajador necesita una empresa activa. `TenantTestCase` la crea y
la deja activa; el cuerpo de la prueba se escribe igual que antes de la
multiempresa.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from .context import reset_current_company, set_current_company
from .models import Company

DEFAULT_SLUG = "demo"


def make_company(slug=DEFAULT_SLUG, *, name=None, country="US", **extra) -> Company:
    """Empresa de prueba. Moneda, zona horaria e idioma se deducen del país."""
    return Company.objects.create(
        name=name or slug.replace("-", " ").title(),
        slug=slug,
        country=country,
        currency=extra.pop("currency", ""),
        timezone=extra.pop("timezone", ""),
        **extra,
    )


def api(path: str, slug: str = DEFAULT_SLUG) -> str:
    """URL de un recurso de empresa: `api("employees/")` → `/api/t/demo/employees/`."""
    return f"/api/t/{slug}/{path.lstrip('/')}"


class TenantTestMixin:
    """Crea una empresa de prueba y la deja activa durante toda la clase.

    Las subclases que definan `setUpTestData` deben llamar primero a
    `super().setUpTestData()`.
    """

    company_slug = DEFAULT_SLUG
    company_country = "US"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.company = make_company(cls.company_slug, country=cls.company_country)
        token = set_current_company(cls.company)
        cls.addClassCleanup(reset_current_company, token)
        # También a nivel de clase: si una subclase sobrescribe `setUp` sin llamar
        # a `super()`, se quedaría sin zona horaria y las horas saldrían en UTC.
        timezone.activate(cls.company.timezone)
        cls.addClassCleanup(timezone.deactivate)

    def setUp(self):
        super().setUp()
        # Se reactiva en cada prueba: ninguna depende del orden de las demás.
        token = set_current_company(self.company)
        self.addCleanup(reset_current_company, token)
        # Lo mismo que hace TenantMiddleware en una petición real, para que las
        # fechas de la prueba se interpreten en la zona horaria de la empresa.
        timezone.activate(self.company.timezone)
        self.addCleanup(timezone.deactivate)

    def url(self, path: str, slug: str | None = None) -> str:
        return api(path, slug or self.company_slug)

    @classmethod
    def make_user(cls, username, role=None, company=None, password="x", **extra):
        """Usuario con un rol en una empresa (sin rol si `role` es None)."""
        from accounts.roles import assign_role

        user = get_user_model().objects.create_user(username, password=password, **extra)
        if role:
            assign_role(user, role, company=company or cls.company)
        return user


class TenantTestCase(TenantTestMixin, TestCase):
    """`TestCase` de Django con una empresa de prueba activa."""
