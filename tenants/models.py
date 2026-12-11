from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.text import slugify

from core.constants import CURRENCY_CHOICES

from .context import current_company
from .managers import TenantManager

COUNTRY_CO = "CO"
COUNTRY_US = "US"
COUNTRY_CHOICES = [
    (COUNTRY_CO, "Colombia"),
    (COUNTRY_US, "Estados Unidos"),
]

LANGUAGE_CHOICES = [
    ("es", "Español"),
    ("en", "English"),
]

# Valores por defecto coherentes por país: al crear la empresa se proponen estos.
COUNTRY_DEFAULTS = {
    COUNTRY_CO: {"currency": "COP", "timezone": "America/Bogota", "language": "es"},
    COUNTRY_US: {"currency": "USD", "timezone": "America/New_York", "language": "en"},
}

# Cómo se llama el número con el que se identifica una empresa en cada país.
# No es traducir: en Estados Unidos no hay NIT, hay EIN, y una certificación
# laboral que diga «identificada con NIT» allí no sirve de nada.
DOCUMENT_LABELS = {COUNTRY_CO: "NIT", COUNTRY_US: "EIN"}


def document_label(country: str) -> str:
    return DOCUMENT_LABELS.get((country or "").upper(), "")


ROLE_ADMINISTRADOR = "Administrador"
ROLE_RRHH = "RRHH"
ROLE_SUPERVISOR = "Supervisor"
ROLE_CHOICES = [
    (ROLE_ADMINISTRADOR, "Administrador"),
    (ROLE_RRHH, "Recursos Humanos"),
    (ROLE_SUPERVISOR, "Supervisor"),
]

# Slugs que no puede tomar una empresa porque chocarían con rutas del frontend o la API.
RESERVED_SLUGS = {
    "admin", "api", "auth", "login", "logout", "static", "media", "health",
    "privacidad", "privacy", "marcar", "mark", "_admin", "superadmin", "t",
}


class Company(models.Model):
    """Empresa cliente. Es la unidad de aislamiento: todo dato de negocio pertenece a una."""

    name = models.CharField("Empresa", max_length=140)
    slug = models.SlugField(
        "Identificador en la URL",
        max_length=60,
        unique=True,
        help_text="Aparece en la dirección: /acme/nomina y /api/t/acme/…",
    )
    country = models.CharField("País", max_length=2, choices=COUNTRY_CHOICES)
    currency = models.CharField("Moneda", max_length=3, choices=CURRENCY_CHOICES)
    # Sin valor por defecto a propósito: si lo tuvieran, una empresa de Estados
    # Unidos se crearía con la hora de Bogotá en cuanto no se indicaran. Los
    # rellena `save()` a partir del país.
    timezone = models.CharField("Zona horaria", max_length=64, blank=True)
    language = models.CharField("Idioma", max_length=2, choices=LANGUAGE_CHOICES, blank=True)

    tax_id = models.CharField(
        "NIT / EIN", max_length=40, blank=True, help_text="NIT en Colombia, EIN en Estados Unidos."
    )
    address = models.CharField("Dirección", max_length=255, blank=True)
    contact_email = models.EmailField("Correo de contacto", blank=True)
    contact_phone = models.CharField("Teléfono de contacto", max_length=40, blank=True)

    active = models.BooleanField("Activa", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Empresa"
        verbose_name_plural = "Empresas"
        ordering = ["name"]

    def clean(self):
        if self.slug:
            self.slug = slugify(self.slug)
            if self.slug in RESERVED_SLUGS:
                raise ValidationError(
                    {"slug": f"«{self.slug}» es un identificador reservado por el sistema."}
                )
        if not self.slug and self.name:
            self.slug = self._unique_slug()

    def _unique_slug(self) -> str:
        base = slugify(self.name) or "empresa"
        if base in RESERVED_SLUGS:
            base = f"{base}-empresa"
        slug, counter = base, 1
        while Company.objects.filter(slug=slug).exclude(pk=self.pk).exists():
            counter += 1
            slug = f"{base}-{counter}"
        return slug

    def save(self, *args, **kwargs):
        if self.name:
            self.name = " ".join(self.name.strip().split())
        if not self.slug:
            self.slug = self._unique_slug()
        # Lo que no se indique se toma del país.
        defaults = COUNTRY_DEFAULTS.get(self.country, {})
        if not self.currency:
            self.currency = defaults.get("currency", "USD")
        if not self.timezone:
            self.timezone = defaults.get("timezone", "America/Bogota")
        if not self.language:
            self.language = defaults.get("language", "es")
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Membership(models.Model):
    """Rol de un usuario dentro de una empresa.

    El rol es por empresa, no global: la misma persona puede ser Administrador en una
    y Supervisor en otra. Sustituye a los grupos de Django, que no distinguen empresa.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField("Rol", max_length=20, choices=ROLE_CHOICES)
    active = models.BooleanField("Activa", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Membresía"
        verbose_name_plural = "Membresías"
        ordering = ["company__name", "user__username"]
        constraints = [
            # Un usuario tiene un único rol por empresa.
            models.UniqueConstraint(fields=["user", "company"], name="uniq_membership_user_company")
        ]
        indexes = [models.Index(fields=["company", "role", "active"])]

    def __str__(self):
        return f"{self.user} · {self.company} · {self.role}"


class TenantModel(models.Model):
    """Base de todo modelo que pertenece a una empresa.

    Aporta la columna `company`, el manager que filtra por la empresa activa y
    `all_objects`, el manager sin filtro para migraciones y procesos de consola.

    Un objeto nace en la empresa activa: si no se indica `company`, se toma la de
    la petición en curso. Así las vistas y los serializadores siguen escribiendo
    `Modelo.objects.create(...)` sin acordarse de la empresa, que es justo donde
    se cuelan los errores. Sin empresa activa ni `company` explícita, la base de
    datos rechaza la fila: falla fuerte y temprano, nunca en silencio.
    """

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s_set",
        verbose_name="Empresa",
    )

    objects = TenantManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

    def _fill_company_from_context(self) -> None:
        if self.company_id is None:
            company = current_company()
            if company is not None:
                self.company_id = company.pk

    # Se engancha en los dos puntos porque los modelos del proyecto llaman a
    # `full_clean()` dentro de su propio `save()`, antes de delegar en el padre.
    def full_clean(self, *args, **kwargs):
        self._fill_company_from_context()
        super().full_clean(*args, **kwargs)

    def save(self, *args, **kwargs):
        self._fill_company_from_context()
        super().save(*args, **kwargs)
