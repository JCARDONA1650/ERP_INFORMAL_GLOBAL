from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from core.constants import CURRENCY_CHOICES
from tenants.models import TenantModel

# Modo de liquidación del periodo. Es del periodo y no de la empresa: una
# empresa colombiana puede liquidar un mes informal y el siguiente formal.
REGIME_INFORMAL = "informal"
REGIME_US_HOURLY = "us_hourly"
REGIME_CO_FORMAL = "co_formal"
# Prestaciones sociales de Colombia. Cada una es un periodo propio porque se
# paga aparte, en su fecha y sobre un tiempo distinto del mes que se liquida.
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

# Los que liquidan prestaciones y no el mes: no consumen el cupo de nóminas del
# plan y, por defecto, no vuelven a cargar el costo a Finanzas.
REGIMENES_PRESTACIONES = frozenset(
    {
        REGIME_CO_PRIMA,
        REGIME_CO_CESANTIAS,
        REGIME_CO_INTERESES,
        REGIME_CO_VACACIONES,
        REGIME_CO_LIQUIDACION,
    }
)

# Los que pagan **el tiempo trabajado**. Entre ellos no se distinguen para
# efectos de pagar dos veces: la misma semana liquidada en informal y en
# «Estados Unidos por hora» paga las mismas horas dos veces, aunque las calcule
# distinto. Por eso cuentan como un solo modo al comprobar que dos periodos no
# se pisen.
REGIMENES_NOMINA = frozenset({REGIME_INFORMAL, REGIME_US_HOURLY, REGIME_CO_FORMAL})


def regimenes_en_conflicto(regime: str) -> frozenset:
    """Con qué modos se pisaría un periodo de este modo.

    Una prestación solo choca consigo misma: la prima y las cesantías del mismo
    semestre son dos pagos distintos y conviven. Una nómina del tiempo
    trabajado choca con cualquier otra, sea del modo que sea.
    """
    return REGIMENES_NOMINA if regime in REGIMENES_NOMINA else frozenset({regime})

STATUS_OPEN = "OPEN"
STATUS_CLOSED = "CLOSED"
PERIOD_STATUS = ((STATUS_OPEN, "Abierta"), (STATUS_CLOSED, "Cerrada"))

MONEY = dict(max_digits=14, decimal_places=2)


class PayrollPeriod(TenantModel):
    """Periodo de nómina. project=None => todos los proyectos."""

    start_date = models.DateField("Inicio")
    end_date = models.DateField("Fin")
    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, null=True, blank=True,
        verbose_name="Proyecto (opcional)",
    )
    status = models.CharField(max_length=10, choices=PERIOD_STATUS, default=STATUS_OPEN)
    regime = models.CharField(
        "Modo de liquidación", max_length=20, choices=REGIME_CHOICES, default=REGIME_INFORMAL
    )

    # Nulo = lo que corresponda al régimen. El mes se carga a la obra; una prima
    # no, porque su costo ya entró como provisión mes a mes y cargarlo otra vez
    # haría que el proyecto la pagara dos veces. Se puede forzar en ambos
    # sentidos: una empresa que empieza a usar el sistema a mitad de año no
    # provisionó nada y sí necesita que el pago llegue a Finanzas.
    posts_expense = models.BooleanField(
        "Llevar el costo a Finanzas", null=True, blank=True, default=None
    )

    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_payroll_periods"
    )
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
        related_name="closed_payroll_periods",
    )

    class Meta:
        ordering = ["-start_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "start_date", "end_date", "project", "regime"],
                name="uniq_period_project",
            ),
            # En PostgreSQL NULL != NULL: se refuerza el caso "todos los proyectos".
            models.UniqueConstraint(
                fields=["company", "start_date", "end_date", "regime"],
                condition=models.Q(project__isnull=True),
                name="uniq_period_all_projects",
            ),
        ]

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError(
                {"end_date": "La fecha final no puede ser menor que la inicial."}
            )

    @property
    def is_open(self) -> bool:
        return self.status == STATUS_OPEN

    @property
    def is_benefit_settlement(self) -> bool:
        """¿Liquida una prestación social en vez del mes trabajado?"""
        return self.regime in REGIMENES_PRESTACIONES

    @property
    def charges_finance(self) -> bool:
        """¿El cierre registra el costo como gasto del proyecto?"""
        if self.posts_expense is None:
            return not self.is_benefit_settlement
        return bool(self.posts_expense)

    def save(self, *args, **kwargs):
        if not self.company_id and self.project_id:
            self.company_id = self.project.company_id
        self.full_clean(validate_unique=False)
        super().save(*args, **kwargs)

    def __str__(self):
        scope = self.project.name if self.project_id else "Todos los proyectos"
        return f"{self.start_date} → {self.end_date} • {scope} • {self.status}"


class PayrollLine(TenantModel):
    period = models.ForeignKey(PayrollPeriod, on_delete=models.CASCADE, related_name="lines")
    employee = models.ForeignKey("workers.Employee", on_delete=models.PROTECT)

    minutes = models.PositiveIntegerField(default=0)
    days = models.PositiveIntegerField("Días trabajados", default=0)
    hourly_rate = models.DecimalField(
        "Tarifa por hora (referencia)", **MONEY, validators=[MinValueValidator(Decimal("0"))]
    )
    # La fija el cálculo a partir del trabajador; si faltara, la de la empresa.
    currency = models.CharField(max_length=3, choices=CURRENCY_CHOICES, blank=True)
    # Neto a pagar: devengado menos deducciones. En los regímenes sin deducciones
    # coincide con el devengado, que es como estaba antes.
    base_amount = models.DecimalField(
        **MONEY, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0"))]
    )
    earnings_amount = models.DecimalField(
        "Devengado", **MONEY, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    deductions_amount = models.DecimalField(
        "Deducciones", **MONEY, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    employer_amount = models.DecimalField(
        "Aportes de la empresa", **MONEY, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    provisions_amount = models.DecimalField(
        "Provisiones", **MONEY, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    adjustment = models.DecimalField("Ajuste (+/-)", **MONEY, default=Decimal("0.00"))
    notes = models.CharField("Motivo del ajuste", max_length=200, blank=True)
    # Avisos del cálculo: no bloquean el pago, lo señalan. Por ejemplo, una tarifa
    # por debajo del salario mínimo del estado.
    warnings = models.JSONField("Avisos del cálculo", default=list, blank=True)
    below_minimum = models.BooleanField(
        "Salario bajo el mínimo", default=False,
        help_text="El contrato paga menos del salario mínimo del país.",
    )

    class Meta:
        ordering = ["employee__full_name"]
        constraints = [
            models.UniqueConstraint(fields=["period", "employee"], name="uniq_line_employee")
        ]

    @property
    def hours_hhmm(self) -> str:
        return f"{self.minutes // 60:02d}:{self.minutes % 60:02d}"

    @property
    def total(self) -> Decimal:
        """Lo que se le paga al trabajador: neto más el ajuste."""
        return (self.base_amount + self.adjustment).quantize(Decimal("0.01"))

    @property
    def employer_cost(self) -> Decimal:
        """Lo que le cuesta a la empresa: devengado, aportes y provisiones.

        Es lo que va a Finanzas. En los regímenes sin aportes coincide con lo que
        se paga, así que el gasto registrado no cambia para ellos.
        """
        return (
            self.earnings_amount
            + self.employer_amount
            + self.provisions_amount
            + self.adjustment
        ).quantize(Decimal("0.01"))

    def clean(self):
        if self.adjustment and not self.notes.strip():
            raise ValidationError({"notes": "Todo ajuste de nómina requiere un motivo."})

    def save(self, *args, **kwargs):
        if not self.company_id:
            self.company_id = self.period.company_id
        if not self.currency:
            self.currency = self.employee.currency or self.period.company.currency
        self.full_clean(validate_unique=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.period} • {self.employee} • {self.hours_hhmm} → {self.currency} {self.total}"


class PayrollConcept(models.Model):
    """Catálogo de conceptos de nómina: horas ordinarias, extras, deducciones…

    El detalle por concepto es lo que hace auditable un pago: el desprendible y
    el reporte se arman leyendo lo que quedó guardado, no recalculando. Si el
    cálculo cambia el año que viene, lo ya liquidado sigue explicándose igual.
    """

    EARNING = "earning"
    DEDUCTION = "deduction"
    EMPLOYER = "employer"
    PROVISION = "provision"
    KIND_CHOICES = [
        (EARNING, "Devengado"),
        (DEDUCTION, "Deducción"),
        (EMPLOYER, "Aporte del empleador"),
        (PROVISION, "Provisión"),
    ]

    code = models.SlugField("Código", max_length=40, unique=True)
    name = models.CharField("Nombre", max_length=120)
    kind = models.CharField("Tipo", max_length=12, choices=KIND_CHOICES, default=EARNING)
    # "ALL" = sirve en cualquier país.
    country = models.CharField("País", max_length=3, default="ALL")
    sort_order = models.PositiveIntegerField("Orden", default=0)

    class Meta:
        verbose_name = "Concepto de nómina"
        verbose_name_plural = "Conceptos de nómina"
        ordering = ["sort_order", "code"]

    def __str__(self):
        return self.name


class PayrollLineConcept(models.Model):
    """Una partida del cálculo de una línea: cuánto, a qué tarifa y por qué."""

    line = models.ForeignKey(PayrollLine, on_delete=models.CASCADE, related_name="concepts")
    concept = models.ForeignKey(PayrollConcept, on_delete=models.PROTECT, related_name="+")
    # Horas, días o unidades, según el concepto.
    quantity = models.DecimalField("Cantidad", max_digits=12, decimal_places=4, default=Decimal("0"))
    rate = models.DecimalField("Tarifa aplicada", **MONEY, default=Decimal("0.00"))
    amount = models.DecimalField("Importe", **MONEY, default=Decimal("0.00"))
    detail = models.CharField("Detalle", max_length=160, blank=True)

    class Meta:
        verbose_name = "Partida de la línea"
        verbose_name_plural = "Partidas de la línea"
        ordering = ["concept__sort_order", "id"]
        constraints = [
            models.UniqueConstraint(fields=["line", "concept"], name="uniq_line_concept")
        ]

    def __str__(self):
        return f"{self.line_id} · {self.concept.code} = {self.amount}"


# Las novedades viven en su propio módulo por tamaño, pero son modelos de esta
# app: se importan aquí para que Django las descubra.
from .novelties import PayrollNovelty  # noqa: E402,F401  (import al final a propósito)
