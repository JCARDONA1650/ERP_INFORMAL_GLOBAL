"""Planes, precios y suscripciones.

El Super Admin arma el catálogo de planes —qué límites tiene cada uno y cuánto
cuesta en pesos y en dólares— y asigna uno a cada empresa con una fecha de
vencimiento. A partir de ahí la aplicación hace dos cosas: no deja pasar de los
límites y avisa (y bloquea) cuando la fecha llega.

No hay pasarela de pago: la activación y la renovación las hace el Super Admin.
"""
import datetime as dt
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from core.constants import CURRENCY_CHOICES
from tenants.models import COUNTRY_CHOICES

COUNTRY_ALL = "ALL"
PLAN_COUNTRY_CHOICES = [*COUNTRY_CHOICES, (COUNTRY_ALL, "Ambos países")]

INTERVAL_MONTHLY = "monthly"
INTERVAL_YEARLY = "yearly"
INTERVAL_CHOICES = [
    (INTERVAL_MONTHLY, "Mensual"),
    (INTERVAL_YEARLY, "Anual"),
]

# Regímenes de liquidación que un plan puede habilitar. Aquí solo se declara qué
# permite cada plan; quien los aplica es `payroll.regimes`. La lista se repite
# para que facturación no dependa de nómina, y una prueba vigila que no se
# separen (`billing/tests_plans.py`).
REGIME_INFORMAL = "informal"
REGIME_US_HOURLY = "us_hourly"
REGIME_CO_FORMAL = "co_formal"
REGIME_CO_PRIMA = "co_prima"
REGIME_CO_CESANTIAS = "co_cesantias"
REGIME_CO_INTERESES = "co_intereses"
REGIME_CO_VACACIONES = "co_vacaciones"
REGIME_CO_LIQUIDACION = "co_liquidacion"
REGIME_CHOICES = [
    (REGIME_INFORMAL, "Informal (horas × tarifa)"),
    (REGIME_US_HOURLY, "Estados Unidos por hora"),
    (REGIME_CO_FORMAL, "Colombia nómina legal"),
    (REGIME_CO_PRIMA, "Colombia · prima de servicios"),
    (REGIME_CO_CESANTIAS, "Colombia · cesantías"),
    (REGIME_CO_INTERESES, "Colombia · intereses de cesantías"),
    (REGIME_CO_VACACIONES, "Colombia · vacaciones"),
    (REGIME_CO_LIQUIDACION, "Colombia · liquidación definitiva"),
]
REGIME_CODES = {code for code, _ in REGIME_CHOICES}

# Liquidan una prestación, no el mes trabajado: no gastan cupo de nóminas.
REGIMENES_PRESTACIONES = frozenset(
    {
        REGIME_CO_PRIMA,
        REGIME_CO_CESANTIAS,
        REGIME_CO_INTERESES,
        REGIME_CO_VACACIONES,
        REGIME_CO_LIQUIDACION,
    }
)

# Límites del plan. La clave es el nombre del campo; el valor, el texto que ve
# el usuario cuando lo alcanza.
LIMIT_LABELS = {
    "max_projects": "proyectos",
    "max_supervisors": "supervisores",
    "max_admins": "administradores",
    "max_hr_users": "usuarios de Recursos Humanos",
    "max_employees_total": "trabajadores",
    "max_employees_per_project": "trabajadores por proyecto",
    "max_payrolls_per_month": "nóminas al mes",
}

# El mismo tope en singular. Un plan de uno decía «permite 1 administradores»,
# que se lee como un error de la aplicación justo cuando hay que confiar en lo
# que dice. La forma la elige quien escribe el mensaje, según el número.
LIMIT_LABELS_SINGULAR = {
    "max_projects": "proyecto",
    "max_supervisors": "supervisor",
    "max_admins": "administrador",
    "max_hr_users": "usuario de Recursos Humanos",
    "max_employees_total": "trabajador",
    "max_employees_per_project": "trabajador por proyecto",
    "max_payrolls_per_month": "nómina al mes",
}


def limit_label(limit: str, cantidad: int = 0) -> str:
    """La etiqueta del tope, en singular o en plural según la cantidad."""
    if cantidad == 1:
        return LIMIT_LABELS_SINGULAR.get(limit, LIMIT_LABELS.get(limit, limit))
    return LIMIT_LABELS.get(limit, limit)


class Plan(models.Model):
    """Lo que una empresa puede hacer y hasta dónde.

    Un límite en `None` es «sin tope». Se usa `None` y no 0 a propósito: 0 sería
    «ninguno», que es un plan que no sirve para nada, y confundir ambos casos
    dejaría a un cliente sin poder crear ni un proyecto.
    """

    code = models.SlugField("Código", max_length=40, unique=True)
    name = models.CharField("Nombre", max_length=120)
    country = models.CharField(
        "País", max_length=3, choices=PLAN_COUNTRY_CHOICES, default=COUNTRY_ALL
    )
    description = models.TextField("Descripción", blank=True)

    max_projects = models.PositiveIntegerField("Proyectos", null=True, blank=True)
    max_supervisors = models.PositiveIntegerField("Supervisores", null=True, blank=True)
    max_admins = models.PositiveIntegerField("Administradores", null=True, blank=True)
    max_hr_users = models.PositiveIntegerField("Usuarios de RRHH", null=True, blank=True)
    max_employees_total = models.PositiveIntegerField("Trabajadores", null=True, blank=True)
    max_employees_per_project = models.PositiveIntegerField(
        "Trabajadores por proyecto", null=True, blank=True
    )
    max_payrolls_per_month = models.PositiveIntegerField(
        "Nóminas al mes", null=True, blank=True
    )

    allowed_regimes = models.JSONField(
        "Regímenes de nómina", default=list, blank=True,
        help_text="Vacío = solo el régimen informal.",
    )
    features = models.JSONField("Funciones", default=dict, blank=True)

    trial_days = models.PositiveIntegerField("Días de prueba", default=0)
    active = models.BooleanField("Activo", default=True)
    sort_order = models.PositiveIntegerField("Orden", default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Plan"
        verbose_name_plural = "Planes"
        ordering = ["sort_order", "name"]

    def clean(self):
        desconocidos = set(self.allowed_regimes or []) - REGIME_CODES
        if desconocidos:
            raise ValidationError(
                {"allowed_regimes": f"Regímenes desconocidos: {', '.join(sorted(desconocidos))}."}
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def limit(self, name: str):
        """Tope del plan para ese límite, o None si no tiene."""
        return getattr(self, name, None)

    def regimes(self) -> list[str]:
        return list(self.allowed_regimes) or [REGIME_INFORMAL]

    def allows(self, feature: str, default=True) -> bool:
        return bool(self.features.get(feature, default))

    def __str__(self):
        return self.name


class PlanPrice(models.Model):
    """Un plan se puede cotizar en pesos y en dólares a la vez."""

    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="prices")
    currency = models.CharField("Moneda", max_length=3, choices=CURRENCY_CHOICES)
    interval = models.CharField("Periodicidad", max_length=10, choices=INTERVAL_CHOICES)
    amount = models.DecimalField(
        "Importe", max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )

    class Meta:
        verbose_name = "Precio del plan"
        verbose_name_plural = "Precios del plan"
        ordering = ["plan__sort_order", "currency", "interval"]
        constraints = [
            models.UniqueConstraint(
                fields=["plan", "currency", "interval"], name="uniq_price_plan_currency_interval"
            )
        ]

    def save(self, *args, **kwargs):
        from core.money import money

        self.amount = money(self.amount, self.currency)
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.plan} · {self.currency} {self.amount} / {self.get_interval_display()}"


STATUS_TRIAL = "trial"
STATUS_ACTIVE = "active"
STATUS_SUSPENDED = "suspended"
STATUS_CANCELLED = "cancelled"
SUBSCRIPTION_STATUS = [
    (STATUS_TRIAL, "En prueba"),
    (STATUS_ACTIVE, "Activa"),
    (STATUS_SUSPENDED, "Suspendida"),
    (STATUS_CANCELLED, "Cancelada"),
]

# Estados en los que la empresa puede trabajar si la fecha aún lo permite.
LIVE_STATUS = (STATUS_TRIAL, STATUS_ACTIVE)


class Subscription(models.Model):
    """El plan que tiene contratado una empresa y hasta cuándo.

    El precio se congela al activar: si mañana sube la tarifa del plan, esta
    empresa sigue con la que aceptó.
    """

    company = models.ForeignKey(
        "tenants.Company", on_delete=models.CASCADE, related_name="subscriptions"
    )
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(
        "Estado", max_length=12, choices=SUBSCRIPTION_STATUS, default=STATUS_ACTIVE
    )

    start_date = models.DateField("Inicio")
    end_date = models.DateField("Vence el")
    grace_days = models.PositiveIntegerField(
        "Días de gracia", default=0,
        help_text="Días que se sigue trabajando tras el vencimiento. 0 = se bloquea al día siguiente.",
    )

    price_amount = models.DecimalField(
        "Precio acordado", max_digits=14, decimal_places=2, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    price_currency = models.CharField("Moneda", max_length=3, choices=CURRENCY_CHOICES)
    interval = models.CharField(
        "Periodicidad", max_length=10, choices=INTERVAL_CHOICES, default=INTERVAL_MONTHLY
    )

    notes = models.TextField("Notas", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        verbose_name = "Suscripción"
        verbose_name_plural = "Suscripciones"
        ordering = ["-start_date", "-id"]
        indexes = [models.Index(fields=["company", "-start_date"])]

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "La fecha de vencimiento no puede ser anterior al inicio."})

    def save(self, *args, **kwargs):
        if not self.price_currency and self.company_id:
            self.price_currency = self.company.currency
        self.full_clean()
        super().save(*args, **kwargs)

    # ── vigencia ──

    @property
    def blocks_on(self):
        """Primer día en que la empresa ya no puede trabajar."""
        return self.end_date + dt.timedelta(days=self.grace_days + 1)

    def days_left(self, today=None) -> int:
        """Días hasta el vencimiento. Negativo si ya pasó."""
        today = today or timezone.localdate()
        return (self.end_date - today).days

    def in_grace(self, today=None) -> bool:
        today = today or timezone.localdate()
        return self.grace_days > 0 and self.end_date < today < self.blocks_on

    def is_live(self, today=None) -> bool:
        """¿La empresa puede trabajar hoy?"""
        if self.status not in LIVE_STATUS:
            return False
        return (today or timezone.localdate()) < self.blocks_on

    def __str__(self):
        return f"{self.company} · {self.plan} · vence {self.end_date}"


class SubscriptionEvent(models.Model):
    """Bitácora de la suscripción: activación, renovación, cambio de plan, suspensión."""

    subscription = models.ForeignKey(
        Subscription, on_delete=models.CASCADE, related_name="events"
    )
    action = models.CharField("Acción", max_length=40)
    detail = models.TextField("Detalle", blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Movimiento de la suscripción"
        verbose_name_plural = "Movimientos de la suscripción"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d} {self.action} · {self.subscription_id}"
