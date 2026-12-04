"""Lectura de los parámetros legales vigentes en una fecha."""
from decimal import Decimal

from .models import LegalParameterSet


class MissingLegalParameters(Exception):
    """No hay parámetros cargados para ese país en esa fecha."""

    def __init__(self, country: str, when):
        self.country = country
        self.when = when
        super().__init__(
            f"No hay parámetros legales de {country} vigentes el {when}. "
            "Cárgalos antes de liquidar (manage.py seed_legal o el panel de Super Admin)."
        )


def parameter_set_for(country: str, when) -> LegalParameterSet | None:
    """El juego vigente en esa fecha: el más reciente que ya había empezado."""
    return (
        LegalParameterSet.objects.filter(
            country=country, active=True, effective_from__lte=when
        )
        .order_by("-effective_from")
        .first()
    )


def parameters_for(country: str, when) -> dict:
    """Valores vigentes en esa fecha. Vacío si no hay nada cargado."""
    juego = parameter_set_for(country, when)
    return juego.values if juego else {}


def require_parameters(country: str, when) -> dict:
    """Como `parameters_for`, pero falla claro si no hay nada cargado."""
    juego = parameter_set_for(country, when)
    if juego is None:
        raise MissingLegalParameters(country, when)
    return juego.values


def get_decimal(values: dict, path: str, default=None) -> Decimal | None:
    """Lee un valor anidado (`"overtime.multiplier"`) como Decimal.

    Los importes y porcentajes se guardan como texto en el JSON para no perder
    precisión al pasar por float: `"15.00"`, no `15.0`.
    """
    actual = values
    for parte in path.split("."):
        if not isinstance(actual, dict) or parte not in actual:
            return default
        actual = actual[parte]
    if actual is None or isinstance(actual, (dict, list)):
        return default
    try:
        return Decimal(str(actual))
    except (ArithmeticError, ValueError):
        return default
