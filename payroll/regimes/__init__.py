"""Modos de liquidación disponibles.

Añadir un país es añadir una estrategia aquí; el motor de nómina no cambia.
"""
from .base import ConceptAmount, EmployeeResult, PayrollRegime
from .colombia import ColombiaFormalRegime
from .informal import InformalRegime
from .prestaciones import (
    CesantiasRegime,
    InteresesCesantiasRegime,
    LiquidacionFinalRegime,
    PrimaRegime,
    VacacionesRegime,
)
from .usa import UsHourlyRegime

_REGIMENES: dict[str, PayrollRegime] = {
    regimen.code: regimen
    for regimen in (
        InformalRegime(),
        UsHourlyRegime(),
        ColombiaFormalRegime(),
        PrimaRegime(),
        CesantiasRegime(),
        InteresesCesantiasRegime(),
        VacacionesRegime(),
        LiquidacionFinalRegime(),
    )
}


class UnknownRegime(Exception):
    """El periodo pide un modo de liquidación que todavía no existe."""


def get_regime(code: str) -> PayrollRegime:
    regimen = _REGIMENES.get(code)
    if regimen is None:
        raise UnknownRegime(f"El modo de liquidación «{code}» no está disponible.")
    return regimen


def available_regimes() -> list[PayrollRegime]:
    return list(_REGIMENES.values())


__all__ = [
    "ConceptAmount",
    "EmployeeResult",
    "PayrollRegime",
    "InformalRegime",
    "UsHourlyRegime",
    "ColombiaFormalRegime",
    "PrimaRegime",
    "CesantiasRegime",
    "InteresesCesantiasRegime",
    "VacacionesRegime",
    "LiquidacionFinalRegime",
    "UnknownRegime",
    "get_regime",
    "available_regimes",
]
