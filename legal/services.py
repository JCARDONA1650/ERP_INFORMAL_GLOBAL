"""Resolución de los parámetros legales vigentes en una fecha.

Dos niveles: los valores oficiales del país y, encima, los propios de la empresa.
Se **mezclan**, no se reemplazan: una empresa que solo quiera ajustar el salario
mínimo no tiene que volver a escribir los otros treinta valores, y lo que no
toque seguirá actualizándose cuando la plataforma publique los del año nuevo.
"""
from copy import deepcopy
from decimal import Decimal

from .models import LegalParameterSet


class MissingLegalParameters(Exception):
    """No hay parámetros cargados para ese país en esa fecha."""

    def __init__(self, country: str, when):
        self.country = country
        self.when = when
        super().__init__(
            f"No hay parámetros legales de {country} vigentes el {when}. "
            "Cárgalos antes de liquidar, en «Parámetros legales»."
        )


def _vigente(country: str, when, company=None) -> LegalParameterSet | None:
    """El juego vigente en esa fecha dentro de su ámbito."""
    return (
        LegalParameterSet.objects.filter(
            country=country, active=True, effective_from__lte=when, company=company
        )
        .order_by("-effective_from")
        .first()
    )


def official_set_for(country: str, when) -> LegalParameterSet | None:
    """Los valores del país que publica la plataforma."""
    return _vigente(country, when, company=None)


def company_set_for(company, when) -> LegalParameterSet | None:
    """Los valores propios de la empresa, si tiene."""
    if company is None:
        return None
    return _vigente(company.country, when, company=company)


def merge_values(base: dict, encima: dict) -> dict:
    """Mezcla profunda: lo de `encima` manda, lo demás se hereda de `base`."""
    resultado = deepcopy(base or {})
    for clave, valor in (encima or {}).items():
        if isinstance(valor, dict) and isinstance(resultado.get(clave), dict):
            resultado[clave] = merge_values(resultado[clave], valor)
        else:
            resultado[clave] = deepcopy(valor)
    return resultado


def parameters_for(country: str, when, company=None) -> dict:
    """Valores vigentes en esa fecha para esa empresa. Vacío si no hay nada."""
    oficial = official_set_for(country, when)
    propio = company_set_for(company, when) if company is not None else None
    if oficial is None and propio is None:
        return {}
    return merge_values(
        oficial.values if oficial else {},
        propio.values if propio else {},
    )


def require_parameters(country: str, when, company=None) -> dict:
    """Como `parameters_for`, pero falla claro si no hay nada cargado."""
    valores = parameters_for(country, when, company)
    if not valores:
        raise MissingLegalParameters(country, when)
    return valores


def origin_of(country: str, when, company=None) -> dict[str, str]:
    """De dónde sale cada valor de primer nivel: «oficial» o «empresa».

    Lo usa la pantalla para que quien edita vea qué está heredando y qué ha
    cambiado su empresa.
    """
    oficial = official_set_for(country, when)
    propio = company_set_for(company, when) if company is not None else None
    origenes = {clave: "oficial" for clave in (oficial.values if oficial else {})}
    for clave in (propio.values if propio else {}):
        origenes[clave] = "empresa"
    return origenes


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


def get_rate(values: dict, path: str, default=None) -> Decimal | None:
    """Un porcentaje guardado como tal (`"8.5"`) devuelto como fracción (`0.085`).

    Los porcentajes se guardan como los escribe la gente —8,5 y no 0,085— porque
    quien los teclea los conoce así y un 0,085 mal puesto no salta a la vista.
    La conversión se hace aquí, en un solo sitio.
    """
    porcentaje = get_decimal(values, path)
    if porcentaje is None:
        return default
    return porcentaje / Decimal(100)
