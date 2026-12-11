"""El tablero de compras: cinco preguntas con respuesta.

No es un informe más. Son las cinco cosas que un dueño de constructora mira
antes de firmar la siguiente compra:

1. **En qué se va la plata y cuándo.** Gasto por mes y por clase.
2. **¿Esta obra todavía deja algo?** Lo gastado contra lo contratado. Es la
   única que compara con un número que no sale de las compras, y por eso es la
   que de verdad decide.
3. **¿A quién le compro?** Los proveedores que más pesan.
4. **¿Cuánto de esto es deducible?** Con factura contra con recibo.
5. **¿Qué máquina me va a costar dinero este mes?** Los equipos y lo que vence.

Todo en la moneda de la empresa: nunca se suman pesos con dólares.
"""
import datetime as dt
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth

from projects.models import Project

from .assets import (
    ACQ_RENTAL,
    STATUS_ACTIVE,
    STATUS_REPAIR,
    Asset,
    proximos_vencimientos,
)
from .models import DOC_FORMAL, KIND_CHOICES, Purchase

TOP_PROVEEDORES = 8


def _cero() -> Decimal:
    return Decimal("0")


def _rango(qs, desde, hasta):
    if desde:
        qs = qs.filter(date__gte=desde)
    if hasta:
        qs = qs.filter(date__lte=hasta)
    return qs


def por_mes_y_clase(desde=None, hasta=None) -> dict:
    """Gasto por mes, abierto por clase de compra.

    Se devuelven los meses que hay, no un calendario completo: un mes sin
    compras no es un cero que mostrar, es un mes en el que no se compró.
    """
    filas = (
        _rango(Purchase.objects.all(), desde, hasta)
        .annotate(mes=TruncMonth("date"))
        .values("mes", "category__kind")
        .annotate(total=Sum("total"))
        .order_by("mes")
    )
    clases = [valor for valor, _ in KIND_CHOICES]
    meses: dict[dt.date, dict[str, Decimal]] = {}
    for fila in filas:
        mes = meses.setdefault(fila["mes"], {c: _cero() for c in clases})
        mes[fila["category__kind"]] = fila["total"] or _cero()

    return {
        "kinds": [{"value": v, "label": t} for v, t in KIND_CHOICES],
        "months": [
            {
                "month": mes.isoformat(),
                "total": str(sum(valores.values())),
                "by_kind": {clase: str(valor) for clase, valor in valores.items()},
            }
            for mes, valores in sorted(meses.items())
        ],
    }


def por_obra_contra_contrato(desde=None, hasta=None) -> list[dict]:
    """Lo comprado para cada obra, contra lo que la obra vale.

    Solo compras: la nómina ya tiene su propia pantalla y mezclarlas aquí
    daría un porcentaje que no se parece a ninguno de los dos.
    """
    gastado = {
        fila["project_id"]: fila["total"] or _cero()
        for fila in _rango(Purchase.objects.all(), desde, hasta)
        .values("project_id")
        .annotate(total=Sum("total"))
    }
    salida = []
    for obra in Project.objects.all():
        total = gastado.get(obra.pk, _cero())
        contrato = obra.contract_value or _cero()
        salida.append(
            {
                "project": obra.pk,
                "project_name": obra.name,
                "purchases": str(total),
                "contract": str(contrato),
                # Sin contrato no hay porcentaje: un 0 ahí se leería como
                # «no se ha gastado nada», que es lo contrario.
                "pct": None if not contrato else str(
                    (total / contrato * 100).quantize(Decimal("0.1"))
                ),
            }
        )
    # De lo que más pesa a lo que menos: en un tablero se mira el que se está
    # comiendo la obra, no el primero del abecedario. A igualdad, por nombre.
    salida.sort(key=lambda o: (-Decimal(o["purchases"]), o["project_name"]))
    return salida


def top_proveedores(desde=None, hasta=None, cuantos: int = TOP_PROVEEDORES) -> list[dict]:
    filas = (
        _rango(Purchase.objects.all(), desde, hasta)
        .values("supplier_id", "supplier__name")
        .annotate(total=Sum("total"), compras=Count("id"))
        .order_by("-total")[:cuantos]
    )
    return [
        {
            "supplier": f["supplier_id"],
            "supplier_name": f["supplier__name"],
            "total": str(f["total"] or _cero()),
            "purchases": f["compras"],
        }
        for f in filas
    ]


def formal_contra_informal(desde=None, hasta=None) -> dict:
    """Cuánto del gasto tiene factura. No bloquea nada: informa.

    En obra se compra con recibo todos los días y eso no es un error; lo que
    sí importa es saber qué parte del gasto respalda una declaración.
    """
    filas = (
        _rango(Purchase.objects.all(), desde, hasta)
        .values("doc_type")
        .annotate(total=Sum("total"), compras=Count("id"))
    )
    por_tipo = {f["doc_type"]: f for f in filas}
    formal = por_tipo.get(DOC_FORMAL, {}).get("total") or _cero()
    informal = sum(
        (f["total"] or _cero()) for tipo, f in por_tipo.items() if tipo != DOC_FORMAL
    )
    total = formal + informal
    return {
        "formal": str(formal),
        "informal": str(informal),
        "total": str(total),
        "formal_pct": None if not total else str(
            (formal / total * 100).quantize(Decimal("0.1"))
        ),
        "purchases": {
            "formal": por_tipo.get(DOC_FORMAL, {}).get("compras", 0),
            "informal": sum(
                f["compras"] for tipo, f in por_tipo.items() if tipo != DOC_FORMAL
            ),
        },
    }


def equipos_y_vencimientos(dias: int = 60) -> dict:
    """Cuántas máquinas hay en pie, qué valen y qué vence pronto."""
    en_uso = Asset.objects.filter(status__in=(STATUS_ACTIVE, STATUS_REPAIR))
    propias = en_uso.exclude(acquisition=ACQ_RENTAL)
    return {
        "in_use": en_uso.count(),
        "owned": propias.count(),
        "rented": en_uso.count() - propias.count(),
        "owned_cost": str(propias.aggregate(t=Sum("cost"))["t"] or _cero()),
        "due": [
            {
                "asset": e.asset_id,
                "asset_name": str(e.asset),
                "type": e.type,
                "type_display": e.get_type_display(),
                "due_on": e.due_on.isoformat(),
                "days_left": e.days_left,
            }
            for e in proximos_vencimientos(dias)
        ],
    }


def overview(desde=None, hasta=None, currency: str = "") -> dict:
    """Las cinco respuestas, en una sola petición."""
    return {
        "currency": currency,
        "from": desde.isoformat() if desde else None,
        "to": hasta.isoformat() if hasta else None,
        "by_month": por_mes_y_clase(desde, hasta),
        "by_project": por_obra_contra_contrato(desde, hasta),
        "top_suppliers": top_proveedores(desde, hasta),
        "documents": formal_contra_informal(desde, hasta),
        "assets": equipos_y_vencimientos(),
    }
