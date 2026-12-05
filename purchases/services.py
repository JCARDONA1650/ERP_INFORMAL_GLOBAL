"""Reglas de las compras: la compra y su gasto van juntos o no van.

La compra no es un gasto más: es la puerta por la que un gasto entra a
Finanzas con proveedor, soporte y clasificación. Por eso lo crea ella, en la
misma transacción, y lo mantiene al día cuando cambia.
"""
import logging
from decimal import Decimal

from django.db import transaction

from accounts.services import audit
from core.money import money
from finance.models import ProjectExpense

from .models import KIND_EQUIPMENT, KIND_PPE, KIND_TOOL, Purchase, PurchaseLine

logger = logging.getLogger(__name__)

# A qué categoría de Finanzas va cada clase de compra. Finanzas tiene su propia
# lista, más corta, y no se toca desde aquí.
CATEGORIA_FINANZAS = {
    KIND_PPE: "tools",
    KIND_TOOL: "tools",
    KIND_EQUIPMENT: "tools",
}
CATEGORIA_POR_DEFECTO = "materials"


class PurchaseError(Exception):
    """Operación de compras no permitida."""


def _numero(valor) -> Decimal:
    """Las líneas llegan del formulario como texto."""
    return valor if isinstance(valor, Decimal) else Decimal(str(valor))


def _descripcion(compra: Purchase) -> str:
    """Lo que se lee en Finanzas: de quién y con qué papel."""
    soporte = compra.doc_number or compra.get_doc_type_display()
    return f"{compra.category.name} · {compra.supplier.name} · {soporte}"[:200]


@transaction.atomic
def save_purchase(compra: Purchase, lineas: list[dict], user) -> Purchase:
    """Guarda la compra con sus líneas y deja su gasto en Finanzas al día.

    El total sale de las líneas cuando las hay: lo que explica el detalle y lo
    que se paga tienen que ser el mismo número, igual que en la nómina.
    """
    if lineas:
        compra.subtotal = sum(
            money(_numero(l["quantity"]) * _numero(l["unit_price"]), compra.currency)
            for l in lineas
        )
    compra.save()

    compra.lines.all().delete()
    for linea in lineas:
        PurchaseLine.objects.create(purchase=compra, **linea)

    _sync_expense(compra, user)
    audit(
        user, "guardar", "Purchase", compra.pk,
        f"{compra.supplier.name} · {compra.currency} {compra.total}",
    )
    logger.info("Compra guardada: id=%s empresa=%s total=%s", compra.pk, compra.company_id, compra.total)
    return compra


def _sync_expense(compra: Purchase, user) -> None:
    """Crea o actualiza **un** gasto en Finanzas por esta compra."""
    datos = {
        "project_id": compra.project_id,
        "date": compra.date,
        "amount": compra.total,
        "currency": compra.currency,
        "category": CATEGORIA_FINANZAS.get(compra.category.kind, CATEGORIA_POR_DEFECTO),
        "description": _descripcion(compra),
    }
    if compra.expense_id:
        gasto = compra.expense
        for campo, valor in datos.items():
            setattr(gasto, campo, valor)
        gasto.save()
        return

    gasto = ProjectExpense.objects.create(created_by=user, **datos)
    compra.expense = gasto
    compra.save(update_fields=["expense"])


@transaction.atomic
def delete_purchase(compra: Purchase, user) -> None:
    """Borra la compra y, con ella, su gasto: no se queda uno sin el otro."""
    gasto = compra.expense
    detalle = f"{compra.supplier.name} · {compra.currency} {compra.total}"
    pk = compra.pk
    compra.delete()
    if gasto is not None:
        gasto.delete()
    audit(user, "borrar", "Purchase", pk, detalle)
