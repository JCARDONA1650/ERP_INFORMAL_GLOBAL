"""Clasificación de la jornada en franjas: diurna, nocturna, dominical y extra.

En Colombia una misma hora se paga distinto según cuándo se trabaje: de noche
lleva recargo, en domingo o festivo lleva otro, y lo que pasa de la jornada
diaria es hora extra. Para liquidar hay que saber cuántas horas cayeron en cada
franja, no solo cuántas se trabajaron.

Dos decisiones que conviene tener presentes:

- **El descuento de almuerzo se reparte proporcionalmente.** La jornada se
  clasifica sobre el horario real de entrada y salida, y después todas las
  franjas se escalan para que sumen exactamente los minutos pagados, que son los
  que ya descuentan el almuerzo o el ajuste manual. Saber en qué franja cayó
  cada minuto de almuerzo exigiría registrarlo, y no se registra.

- **Las horas extra son las últimas del turno.** Pasada la jornada diaria, lo
  que sigue es extra, y se cobra con el recargo de la franja en la que caiga.
  Es la lectura habitual y la que favorece al trabajador cuando el turno se
  alarga hacia la noche.
"""
import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal

MINUTOS_POR_HORA = Decimal(60)

# Las ocho franjas posibles: cuatro tipos de hora, ordinaria o extra.
DIURNA = "diurna"
NOCTURNA = "nocturna"
DOMINICAL_DIURNA = "dominical_diurna"
DOMINICAL_NOCTURNA = "dominical_nocturna"
FRANJAS = (DIURNA, NOCTURNA, DOMINICAL_DIURNA, DOMINICAL_NOCTURNA)


@dataclass
class Franjas:
    """Horas de una jornada repartidas por franja."""

    ordinarias: dict[str, Decimal] = field(default_factory=lambda: {f: Decimal("0") for f in FRANJAS})
    extras: dict[str, Decimal] = field(default_factory=lambda: {f: Decimal("0") for f in FRANJAS})

    @property
    def total(self) -> Decimal:
        return sum(self.ordinarias.values()) + sum(self.extras.values())

    def add(self, otra: "Franjas") -> None:
        for franja in FRANJAS:
            self.ordinarias[franja] += otra.ordinarias[franja]
            self.extras[franja] += otra.extras[franja]


def is_night(momento: dt.time, desde: dt.time, hasta: dt.time) -> bool:
    """¿Esa hora cae en la franja nocturna? La franja cruza la medianoche."""
    if desde <= hasta:  # franja que no cruza (poco habitual, pero posible)
        return desde <= momento < hasta
    return momento >= desde or momento < hasta


def _cortes(inicio: dt.datetime, fin: dt.datetime, desde: dt.time, hasta: dt.time) -> list[dt.datetime]:
    """Momentos en los que la jornada cambia de franja: medianoches y bordes de la noche."""
    puntos = {inicio, fin}
    dia = inicio.date() - dt.timedelta(days=1)
    while dia <= fin.date() + dt.timedelta(days=1):
        for hora in (dt.time(0, 0), desde, hasta):
            punto = dt.datetime.combine(dia, hora, tzinfo=inicio.tzinfo)
            if inicio < punto < fin:
                puntos.add(punto)
        dia += dt.timedelta(days=1)
    return sorted(puntos)


def classify_shift(
    inicio: dt.datetime,
    fin: dt.datetime,
    minutos_pagados: int,
    *,
    night_from: dt.time,
    night_to: dt.time,
    daily_limit_hours: Decimal,
    is_rest_day,
) -> Franjas:
    """Reparte una jornada entre las ocho franjas.

    `inicio` y `fin` tienen que venir **en hora local de la obra**: las franjas
    son horas de reloj, y con la marca en UTC un turno de noche en Bogotá se
    clasificaría con la hora de Greenwich.

    `minutos_pagados` son los que de verdad se pagan (ya sin almuerzo y con el
    ajuste manual aplicado); las franjas se escalan para sumar exactamente eso.
    `is_rest_day(fecha)` dice si ese día es domingo o festivo.
    """
    resultado = Franjas()
    if inicio is None or fin is None or fin <= inicio or minutos_pagados <= 0:
        return resultado

    brutos = Decimal((fin - inicio).total_seconds()) / Decimal(60)
    if brutos <= 0:
        return resultado
    # Lo pagado puede ser menor que lo bruto (almuerzo) o distinto (ajuste manual).
    escala = Decimal(minutos_pagados) / brutos

    limite = daily_limit_hours * MINUTOS_POR_HORA
    acumulado = Decimal("0")
    puntos = _cortes(inicio, fin, night_from, night_to)

    for desde, hasta in zip(puntos, puntos[1:]):
        minutos = (Decimal((hasta - desde).total_seconds()) / Decimal(60)) * escala
        if minutos <= 0:
            continue

        medio = desde + (hasta - desde) / 2
        nocturna = is_night(medio.timetz().replace(tzinfo=None), night_from, night_to)
        descanso = is_rest_day(medio.date())
        if descanso:
            franja = DOMINICAL_NOCTURNA if nocturna else DOMINICAL_DIURNA
        else:
            franja = NOCTURNA if nocturna else DIURNA

        # Lo que quepa dentro de la jornada diaria es ordinario; el resto, extra.
        ordinarios = max(Decimal("0"), min(minutos, limite - acumulado))
        extras = minutos - ordinarios
        acumulado += minutos

        resultado.ordinarias[franja] += ordinarios / MINUTOS_POR_HORA
        resultado.extras[franja] += extras / MINUTOS_POR_HORA

    return resultado
