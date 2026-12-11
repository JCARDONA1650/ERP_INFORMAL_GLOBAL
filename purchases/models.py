"""Compras: todo lo que la empresa paga fuera de la nómina.

Materiales, dotación, herramienta y maquinaria. Cada compra entra con su
proveedor, su documento y su obra, y deja **un** gasto en Finanzas enlazado:
no se duplica el movimiento, se le pone nombre y apellido.

Lo que no hay aquí es inventario. Saber cuánta pintura queda en la obra exige
consumos y conteos; esto responde a cuánto se gastó y en qué, que es la
pregunta que se hace quien paga.
"""
import re
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from core.money import money
from tenants.models import TenantModel

MONEY = dict(max_digits=14, decimal_places=2)
POSITIVE = [MinValueValidator(Decimal("0.00"))]

# Qué se compró. Decide qué pide el formulario y, en la maquinaria, si además
# nace una ficha de activo.
KIND_MATERIAL = "material"
KIND_PPE = "ppe"
KIND_TOOL = "tool"
KIND_EQUIPMENT = "equipment"
KIND_CHOICES = [
    (KIND_MATERIAL, "Material de obra"),
    (KIND_PPE, "Dotación y EPP"),
    (KIND_TOOL, "Herramienta menor"),
    (KIND_EQUIPMENT, "Maquinaria y equipo"),
]

# Con qué se soporta. Describe el papel, no el régimen de nómina de la empresa:
# una empresa que liquida informal puede comprar con factura, y al revés.
DOC_FORMAL = "formal"
DOC_INFORMAL = "informal"
DOC_CHOICES = [
    (DOC_FORMAL, "Factura o documento equivalente"),
    (DOC_INFORMAL, "Recibo o cuenta de cobro"),
]


# «901555777-1» y «901555777» son el mismo NIT: lo de después del guion es el
# dígito de verificación, que se calcula a partir del resto. Un EIN
# estadounidense («59-1234567») también lleva guion, pero con siete cifras
# detrás: ahí el guion es solo cómo se escribe, y «591234567» es el mismo EIN.
NIT_CON_DV = re.compile(r"^(\d{5,15})-(\d)$")


def clave_fiscal(tax_id: str) -> str:
    """Con qué se compara un documento para saber si ya existe.

    Primero el dígito de verificación colombiano, que **sí** es un dato aparte;
    después los guiones que quedan, que son solo presentación. En los dos casos
    lo que se guarda es lo que la persona escribió: el documento se imprime en
    la factura tal cual.
    """
    limpio = (tax_id or "").strip().upper().replace(".", "").replace(" ", "")
    con_dv = NIT_CON_DV.match(limpio)
    if con_dv:
        return con_dv.group(1)
    return limpio.replace("-", "")


class Supplier(TenantModel):
    """A quién se le compra. Se reutiliza entre compras; no se borra, se desactiva."""

    tax_id = models.CharField(
        "NIT, cédula o EIN", max_length=30,
        help_text="El número con el que factura. Sin puntos.",
    )
    name = models.CharField("Razón social o nombre", max_length=140)
    contact_name = models.CharField("Contacto", max_length=120, blank=True)
    phone = models.CharField("Teléfono", max_length=40, blank=True)
    email = models.EmailField("Correo", blank=True)
    city = models.CharField("Ciudad o estado", max_length=120, blank=True)
    notes = models.CharField("Observaciones", max_length=200, blank=True)
    active = models.BooleanField("Activo", default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Proveedor"
        verbose_name_plural = "Proveedores"
        ordering = ["name"]
        constraints = [
            # El mismo NIT puede existir en dos empresas distintas: son clientes
            # distintos de la plataforma y no se ven entre sí.
            models.UniqueConstraint(
                fields=["company", "tax_id"], name="uniq_supplier_tax_id_company"
            )
        ]

    def save(self, *args, **kwargs):
        self._fill_company_from_context()
        if self.tax_id:
            # Se guarda como lo escribieron, sin puntos: el dígito de
            # verificación es parte del documento y se imprime en la factura.
            self.tax_id = self.tax_id.strip().upper().replace(".", "")
        if self.name:
            self.name = " ".join(self.name.strip().split())
        self.full_clean(validate_unique=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.tax_id})"


class PurchaseCategory(TenantModel):
    """«Pintura», «Concreto», «EPP»… Cada empresa arma las suyas."""

    name = models.CharField("Nombre", max_length=80)
    kind = models.CharField("Clase", max_length=12, choices=KIND_CHOICES, default=KIND_MATERIAL)
    active = models.BooleanField("Activa", default=True)

    class Meta:
        verbose_name = "Categoría de compra"
        verbose_name_plural = "Categorías de compra"
        ordering = ["kind", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "name"], name="uniq_purchase_category_company"
            )
        ]

    def save(self, *args, **kwargs):
        self._fill_company_from_context()
        if self.name:
            self.name = " ".join(self.name.strip().split())
        self.full_clean(validate_unique=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.get_kind_display()})"


class Purchase(TenantModel):
    """Una compra con su soporte. Deja un gasto en Finanzas, no dos."""

    date = models.DateField("Fecha")
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="purchases", verbose_name="Proveedor"
    )
    category = models.ForeignKey(
        PurchaseCategory, on_delete=models.PROTECT, related_name="purchases",
        verbose_name="Categoría",
    )
    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, related_name="purchases",
        verbose_name="Obra",
    )

    doc_type = models.CharField("Soporte", max_length=10, choices=DOC_CHOICES, default=DOC_FORMAL)
    doc_number = models.CharField("Número del documento", max_length=40, blank=True)
    attachment = models.FileField("Adjunto", upload_to="compras/%Y/%m/", blank=True, null=True)

    subtotal = models.DecimalField("Subtotal", **MONEY, validators=POSITIVE, default=Decimal("0"))
    tax = models.DecimalField("Impuesto", **MONEY, validators=POSITIVE, default=Decimal("0"))
    total = models.DecimalField("Total", **MONEY, validators=POSITIVE, default=Decimal("0"))

    # Para lo que se pagó en otra moneda: se guarda lo que se pagó y a cuánto,
    # pero el total que suma el tablero siempre es el de la empresa.
    original_currency = models.CharField("Moneda pagada", max_length=3, blank=True)
    original_amount = models.DecimalField(
        "Importe en esa moneda", **MONEY, validators=POSITIVE, null=True, blank=True
    )
    fx_rate = models.DecimalField(
        "Tasa de cambio", max_digits=14, decimal_places=6, null=True, blank=True
    )

    notes = models.CharField("Observaciones", max_length=250, blank=True)

    # El gasto que esta compra dejó en Finanzas. Uno, no dos.
    expense = models.OneToOneField(
        "finance.ProjectExpense", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="purchase", verbose_name="Gasto en Finanzas",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Compra"
        verbose_name_plural = "Compras"
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["company", "date"])]
        constraints = [
            # La misma factura del mismo proveedor no se registra dos veces. Las
            # compras sin número —un recibo de ferretería— no entran en la regla.
            models.UniqueConstraint(
                fields=["company", "supplier", "doc_number"],
                condition=~models.Q(doc_number=""),
                name="uniq_purchase_doc_supplier",
            )
        ]

    @property
    def currency(self) -> str:
        """La de la empresa. No se elige: así los totales nunca mezclan monedas."""
        return self.company.currency if self.company_id else ""

    def clean(self):
        if self.subtotal is not None and self.tax is not None:
            esperado = money(self.subtotal + self.tax, self.currency)
            if self.total and self.total != esperado:
                raise ValidationError(
                    {"total": f"El total no cuadra: {self.subtotal} + {self.tax} = {esperado}."}
                )
        if self.original_currency and not self.fx_rate:
            raise ValidationError(
                {"fx_rate": "Si se pagó en otra moneda, hace falta la tasa de cambio."}
            )

    def save(self, *args, **kwargs):
        self._fill_company_from_context()
        if self.doc_number:
            self.doc_number = self.doc_number.strip().upper()
        moneda = self.currency
        self.subtotal = money(self.subtotal or 0, moneda)
        self.tax = money(self.tax or 0, moneda)
        self.total = money(self.subtotal + self.tax, moneda)
        if self.original_currency:
            self.original_currency = self.original_currency.upper()
        self.full_clean(validate_unique=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.date} · {self.supplier.name} · {self.currency} {self.total}"


class PurchaseLine(models.Model):
    """Qué se compró, cuánto y a qué precio. El detalle que explica el total."""

    purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE, related_name="lines")
    description = models.CharField("Descripción", max_length=160)
    quantity = models.DecimalField(
        "Cantidad", max_digits=12, decimal_places=3, default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    unit = models.CharField("Unidad", max_length=20, blank=True, help_text="Galón, bulto, kg…")
    unit_price = models.DecimalField("Precio unitario", **MONEY, validators=POSITIVE)
    amount = models.DecimalField("Importe", **MONEY, validators=POSITIVE, default=Decimal("0"))

    class Meta:
        verbose_name = "Línea de la compra"
        verbose_name_plural = "Líneas de la compra"
        ordering = ["id"]

    def save(self, *args, **kwargs):
        moneda = self.purchase.currency if self.purchase_id else ""
        self.amount = money(self.quantity * self.unit_price, moneda)
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.description} · {self.quantity} × {self.unit_price}"


# Los equipos y la dotación viven en su propio módulo por tamaño, pero son
# modelos de esta app: se importan aquí para que Django los descubra.
from .assets import Asset, AssetEvent  # noqa: E402,F401  (import al final a propósito)
from .ppe import PpeDelivery  # noqa: E402,F401
