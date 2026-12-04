from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models

from core.constants import CURRENCY_CHOICES
from tenants.models import TenantModel

PAY_HOURLY = "hourly"
PAY_DAILY = "daily"
PAY_MONTHLY = "monthly"
PAY_TYPE_CHOICES = [
    (PAY_HOURLY, "Por hora"),
    (PAY_DAILY, "Por día"),
    (PAY_MONTHLY, "Salario mensual"),
]

# Datos que solo pide la nómina formal colombiana. Quedan vacíos en una empresa
# de Estados Unidos o en una colombiana que liquide informal.
CONTRACT_INDEFINIDO = "indefinido"
CONTRACT_FIJO = "fijo"
CONTRACT_OBRA = "obra_labor"
CONTRACT_APRENDIZ = "aprendiz"
CONTRACT_CHOICES = [
    (CONTRACT_INDEFINIDO, "Término indefinido"),
    (CONTRACT_FIJO, "Término fijo"),
    (CONTRACT_OBRA, "Obra o labor"),
    (CONTRACT_APRENDIZ, "Aprendizaje (SENA)"),
]

# Clase de riesgo de la ARL. La construcción suele ir en la V.
ARL_CHOICES = [
    ("i", "I — riesgo mínimo"),
    ("ii", "II — riesgo bajo"),
    ("iii", "III — riesgo medio"),
    ("iv", "IV — riesgo alto"),
    ("v", "V — riesgo máximo"),
]

name_validator = RegexValidator(
    regex=r"^[A-Za-zÁÉÍÓÚáéíóúÑñ\s]+$",
    message="El nombre solo puede contener letras y espacios.",
)

document_validator = RegexValidator(
    regex=r"^[A-Za-z0-9\-\.]+$",
    message="El documento solo puede contener letras, números, guiones o puntos.",
)


class Employee(TenantModel):
    """Trabajador. El identificador interno (pk) es lo que identifica a la persona,
    no el nombre: puede haber homónimos."""

    document_id = models.CharField(
        "Documento / ID",
        max_length=50,
        blank=True,
        null=True,
        validators=[document_validator],
        help_text="Opcional. Puede contener letras, números, guiones o puntos.",
    )
    full_name = models.CharField(
        "Nombre completo", max_length=150, validators=[name_validator]
    )
    position = models.CharField("Cargo", max_length=100, blank=True)

    pay_type = models.CharField(
        "Tipo de pago", max_length=10, choices=PAY_TYPE_CHOICES, default=PAY_HOURLY
    )
    hourly_rate = models.DecimalField(
        "Tarifa por hora vigente",
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    daily_rate = models.DecimalField(
        "Valor por día (supervisores)",
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    # Sin valor por defecto: la moneda es la de la empresa. Con un "USD" fijo,
    # una empresa colombiana crearía trabajadores en dólares sin que nadie lo note.
    currency = models.CharField(
        "Moneda", max_length=3, choices=CURRENCY_CHOICES, blank=True
    )

    # ── nómina formal (Colombia) ──
    contract_type = models.CharField(
        "Tipo de contrato", max_length=15, choices=CONTRACT_CHOICES, blank=True
    )
    monthly_salary = models.DecimalField(
        "Salario mensual", max_digits=14, decimal_places=2, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Para quien se liquida con salario mensual.",
    )
    integral_salary = models.BooleanField(
        "Salario integral", default=False,
        help_text="Desde 13 SMMLV. No causa prestaciones ni auxilio de transporte.",
    )
    arl_risk_class = models.CharField(
        "Clase de riesgo (ARL)", max_length=3, choices=ARL_CHOICES, blank=True
    )
    eps = models.CharField("EPS", max_length=120, blank=True)
    afp = models.CharField("Fondo de pensiones", max_length=120, blank=True)
    ccf = models.CharField("Caja de compensación", max_length=120, blank=True)
    hire_date = models.DateField("Fecha de ingreso", null=True, blank=True)
    termination_date = models.DateField("Fecha de retiro", null=True, blank=True)

    active = models.BooleanField("Activo", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name"]
        constraints = [
            # El documento identifica a la persona dentro de su empresa; dos empresas
            # distintas pueden tener al mismo trabajador sin chocar entre sí.
            models.UniqueConstraint(
                fields=["company", "document_id"],
                condition=models.Q(document_id__isnull=False),
                name="uniq_employee_document_company",
            )
        ]

    def _normalize(self):
        # La empresa normalmente la pone `full_clean()`, que corre después: aquí
        # se adelanta porque la moneda sale de ella.
        self._fill_company_from_context()
        if not self.currency and self.company_id:
            self.currency = self.company.currency
        if self.full_name:
            self.full_name = " ".join(self.full_name.strip().split())
        if self.document_id:
            self.document_id = self.document_id.strip().upper()
        else:
            # Evita que '' choque con la restricción de unicidad.
            self.document_id = None

    def clean(self):
        self._normalize()
        if self.hire_date and self.termination_date and self.termination_date < self.hire_date:
            raise ValidationError(
                {"termination_date": "El retiro no puede ser anterior al ingreso."}
            )

    @property
    def daily_salary(self) -> Decimal:
        """Salario de un día. En Colombia el mes de nómina son 30 días siempre,
        tenga 28 o 31: es la base legal para prorratear."""
        return (self.monthly_salary / Decimal(30)) if self.monthly_salary else Decimal("0")

    def save(self, *args, **kwargs):
        # Se normaliza antes de validar para que los validadores vean el valor final.
        self._normalize()
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        if self.document_id:
            return f"{self.full_name} ({self.document_id})"
        return self.full_name


class RateHistory(TenantModel):
    """Tarifa por hora con su fecha de vigencia. La nómina aplica cada tarifa
    a los días que le corresponden (cambios a mitad de quincena)."""

    employee = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="rate_history"
    )
    rate = models.DecimalField(
        "Tarifa por hora",
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    effective_from = models.DateField("Vigente desde")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "effective_from"], name="uniq_rate_employee_date"
            )
        ]

    def clean(self):
        if self.rate is not None and self.rate < Decimal("0.00"):
            raise ValidationError({"rate": "La tarifa no puede ser negativa."})

    def save(self, *args, **kwargs):
        if self.employee_id and not self.company_id:
            self.company_id = self.employee.company_id
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.employee} • {self.rate} desde {self.effective_from}"
