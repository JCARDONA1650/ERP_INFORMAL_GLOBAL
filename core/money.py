"""Redondeo del dinero según la moneda.

El peso colombiano no se parte: no circulan centavos. Una nómina en COP que
arrastre dos decimales produce totales que no cuadran con lo que de verdad se
paga, y los reportes muestran cifras que nadie reconoce. El dólar sí usa
centavos. Por eso el redondeo no puede ser una constante del proyecto: depende
de la moneda de cada empresa.

Todo cálculo que termine en un importe guardado o mostrado pasa por aquí.
"""
from decimal import ROUND_HALF_UP, Decimal

# Monedas sin fracción en circulación. Lo que no esté aquí usa dos decimales.
CURRENCY_DECIMALS = {
    "COP": 0,
    "USD": 2,
}
DEFAULT_DECIMALS = 2

_QUANTUM = {0: Decimal("1"), 1: Decimal("0.1"), 2: Decimal("0.01")}


def decimals_for(currency: str | None) -> int:
    """Decimales con los que se maneja esa moneda."""
    return CURRENCY_DECIMALS.get((currency or "").upper(), DEFAULT_DECIMALS)


def quantum_for(currency: str | None) -> Decimal:
    """Unidad mínima: `Decimal("1")` en pesos, `Decimal("0.01")` en dólares."""
    return _QUANTUM[decimals_for(currency)]


def money(value, currency: str | None, rounding: str = ROUND_HALF_UP) -> Decimal:
    """Redondea un importe a la unidad mínima de su moneda."""
    if not isinstance(value, Decimal):
        value = Decimal(str(value))
    return value.quantize(quantum_for(currency), rounding=rounding)


def excel_number_format(currency: str | None) -> str:
    """Formato de celda para la exportación a Excel."""
    return "#,##0" if decimals_for(currency) == 0 else "#,##0.00"
