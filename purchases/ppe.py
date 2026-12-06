"""Dotación: a quién se le entregó qué, y cuándo.

Comprar cascos deja un gasto. Entregarlos deja una responsabilidad: quién los
tiene, de qué talla, desde cuándo y cuándo le toca el siguiente juego. Son dos
cosas distintas y por eso son dos tablas: una caja de botas comprada el lunes
puede repartirse entre seis personas el jueves.

En Colombia la dotación es una obligación: el artículo 230 del Código
Sustantivo del Trabajo la manda tres veces al año —30 de abril, 31 de agosto y
20 de diciembre— para quien gana hasta dos salarios mínimos. La aplicación
**registra y avisa de los días que han pasado**; a quién le corresponde lo
decide quien la entrega, que es el que conoce el contrato.
"""
import datetime as dt
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from tenants.models import TenantModel

# Cada cuánto se vuelve a mirar a un trabajador. Son los cuatro meses del
# artículo 230: no es un cálculo legal, es el aviso de que ya toca revisarlo.
CICLO_DIAS = 120


class PpeDelivery(TenantModel):
    """Una entrega de dotación o EPP a un trabajador."""

    employee = models.ForeignKey(
        "workers.Employee", on_delete=models.PROTECT, related_name="ppe_deliveries",
        verbose_name="Trabajador",
    )
    item = models.CharField("Qué se entregó", max_length=120)
    size = models.CharField("Talla", max_length=20, blank=True)
    quantity = models.DecimalField(
        "Cantidad", max_digits=10, decimal_places=2, default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    delivered_on = models.DateField("Fecha de entrega")

    # De qué compra salió. Es opcional a propósito: en obra se entrega lo que
    # había en la bodega, y exigir la factura para poder registrar la entrega
    # haría que no se registre ninguna.
    purchase_line = models.ForeignKey(
        "purchases.PurchaseLine", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="ppe_deliveries", verbose_name="Línea de la compra",
    )
    project = models.ForeignKey(
        "projects.Project", null=True, blank=True, on_delete=models.PROTECT,
        related_name="ppe_deliveries", verbose_name="Obra",
    )
    signed = models.BooleanField(
        "Firmada", default=False,
        help_text="Si el trabajador firmó el recibido. Es la prueba de la entrega.",
    )
    notes = models.CharField("Observaciones", max_length=200, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Entrega de dotación"
        verbose_name_plural = "Entregas de dotación"
        ordering = ["-delivered_on", "-id"]
        indexes = [models.Index(fields=["company", "delivered_on"])]

    def clean(self):
        from django.utils import timezone

        if self.delivered_on and self.delivered_on > timezone.localdate():
            raise ValidationError({"delivered_on": "No se puede entregar algo mañana."})

    def save(self, *args, **kwargs):
        self._fill_company_from_context()
        if self.item:
            self.item = " ".join(self.item.strip().split())
        if self.size:
            self.size = self.size.strip().upper()
        if self.project_id is None and self.employee_id:
            # La obra donde está el trabajador, para no teclearla: una entrega
            # sin obra no se puede mirar por obra, que es como se mira.
            self.project = self.employee.projects.first()
        self.full_clean(validate_unique=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.employee.full_name} · {self.item} · {self.delivered_on}"


def pendientes(dias: int = CICLO_DIAS) -> list[dict]:
    """Trabajadores activos sin dotación desde hace más de `dias`.

    Los que nunca han recibido nada van primero: son los que de verdad están
    sin nada, no los que ya van para el segundo juego.
    """
    from django.db.models import Max
    from django.utils import timezone

    from workers.models import Employee

    hoy = timezone.localdate()
    limite = hoy - dt.timedelta(days=dias)
    filas = (
        Employee.objects.filter(active=True)
        .annotate(ultima=Max("ppe_deliveries__delivered_on"))
        .filter(models.Q(ultima__isnull=True) | models.Q(ultima__lt=limite))
        .order_by("full_name")
    )
    return [
        {
            "employee": e.pk,
            "employee_name": e.full_name,
            "last_delivery": e.ultima,
            "days_since": None if e.ultima is None else (hoy - e.ultima).days,
        }
        for e in filas
    ]
