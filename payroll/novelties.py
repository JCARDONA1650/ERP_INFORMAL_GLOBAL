"""Novedades de nómina: lo que interrumpe o modifica el pago de un periodo.

Una incapacidad, una licencia o unas vacaciones cambian lo que se paga ese mes.
Se registran aparte de la asistencia a propósito: la asistencia dice qué pasó en
la obra, la novedad dice qué dice la ley que hay que pagar.
"""
import datetime as dt
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from tenants.models import TenantModel

INCAPACIDAD_GENERAL = "incapacidad_general"
INCAPACIDAD_LABORAL = "incapacidad_laboral"
LICENCIA_REMUNERADA = "licencia_remunerada"
LICENCIA_NO_REMUNERADA = "licencia_no_remunerada"
VACACIONES = "vacaciones"
AUSENCIA = "ausencia"
SUSPENSION = "suspension"

NOVELTY_CHOICES = [
    (INCAPACIDAD_GENERAL, "Incapacidad por enfermedad general"),
    (INCAPACIDAD_LABORAL, "Incapacidad por accidente o enfermedad laboral"),
    (LICENCIA_REMUNERADA, "Licencia remunerada"),
    (LICENCIA_NO_REMUNERADA, "Licencia no remunerada"),
    (VACACIONES, "Vacaciones"),
    (AUSENCIA, "Ausencia injustificada"),
    (SUSPENSION, "Suspensión"),
]

# Porcentaje del salario que se paga por defecto en cada caso. Es editable en
# cada novedad: hay convenciones y casos particulares que mandan sobre esto.
PORCENTAJE_POR_DEFECTO = {
    INCAPACIDAD_GENERAL: Decimal("66.67"),
    INCAPACIDAD_LABORAL: Decimal("100"),
    LICENCIA_REMUNERADA: Decimal("100"),
    LICENCIA_NO_REMUNERADA: Decimal("0"),
    VACACIONES: Decimal("100"),
    AUSENCIA: Decimal("0"),
    SUSPENSION: Decimal("0"),
}

# Días que no se pagan como salario ordinario aunque la persona siga vinculada.
INTERRUMPEN_SALARIO = {
    INCAPACIDAD_GENERAL,
    INCAPACIDAD_LABORAL,
    LICENCIA_REMUNERADA,
    LICENCIA_NO_REMUNERADA,
    VACACIONES,
    AUSENCIA,
    SUSPENSION,
}

# Durante estos días no se causa auxilio de transporte: no hay desplazamiento.
SIN_AUXILIO = {
    INCAPACIDAD_GENERAL,
    INCAPACIDAD_LABORAL,
    LICENCIA_NO_REMUNERADA,
    VACACIONES,
    AUSENCIA,
    SUSPENSION,
}


class PayrollNovelty(TenantModel):
    """Días de incapacidad, licencia, vacaciones o ausencia de un trabajador."""

    employee = models.ForeignKey(
        "workers.Employee", on_delete=models.CASCADE, related_name="novelties"
    )
    kind = models.CharField("Tipo", max_length=25, choices=NOVELTY_CHOICES)
    start_date = models.DateField("Desde")
    end_date = models.DateField("Hasta")
    percentage = models.DecimalField(
        "Porcentaje que se paga", max_digits=5, decimal_places=2,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
        help_text="Sobre el salario del día. Por defecto, el que marca la ley para ese tipo.",
    )
    document = models.FileField("Soporte", upload_to="novedades/%Y/%m/", blank=True, null=True)
    notes = models.CharField("Observaciones", max_length=200, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        verbose_name = "Novedad de nómina"
        verbose_name_plural = "Novedades de nómina"
        ordering = ["-start_date", "-id"]
        indexes = [models.Index(fields=["employee", "start_date"])]

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "La fecha final no puede ser menor que la inicial."})

    def save(self, *args, **kwargs):
        if self.employee_id and not self.company_id:
            self.company_id = self.employee.company_id
        if self.percentage in (None, ""):
            self.percentage = PORCENTAJE_POR_DEFECTO.get(self.kind, Decimal("0"))
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def days(self) -> int:
        """Días calendario que cubre la novedad, ambos extremos incluidos."""
        return (self.end_date - self.start_date).days + 1

    def days_within(self, start: dt.date, end: dt.date) -> int:
        """Días de la novedad que caen dentro de un periodo de nómina."""
        desde = max(self.start_date, start)
        hasta = min(self.end_date, end)
        return max(0, (hasta - desde).days + 1)

    def dates_within(self, start: dt.date, end: dt.date):
        """Las fechas concretas que caen dentro del periodo."""
        desde = max(self.start_date, start)
        hasta = min(self.end_date, end)
        dia = desde
        while dia <= hasta:
            yield dia
            dia += dt.timedelta(days=1)

    @property
    def interrupts_salary(self) -> bool:
        return self.kind in INTERRUMPEN_SALARIO

    @property
    def suspends_transport_allowance(self) -> bool:
        return self.kind in SIN_AUXILIO

    def __str__(self):
        return f"{self.employee} · {self.get_kind_display()} · {self.start_date} a {self.end_date}"
