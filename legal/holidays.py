"""Calendario de festivos por país.

Hace falta antes que la nómina: en Colombia el trabajo en festivo tiene recargo,
así que saber qué día es festivo deja de ser un adorno del calendario y pasa a
ser parte del cálculo del pago.

Colombia sigue la Ley 51 de 1983 («ley Emiliani»): varios festivos de fecha fija
se trasladan al lunes siguiente, y cinco dependen de la Pascua. Estados Unidos
usa los once festivos federales; los de fecha fija que caen en fin de semana se
observan el viernes o el lunes contiguo (5 U.S.C. § 6103).

Se calculan, no se listan año por año: una tabla escrita a mano se queda corta
en cuanto pasa el año y nadie se acuerda de actualizarla.
"""
import datetime as dt
from functools import lru_cache

CO = "CO"
US = "US"


def easter_sunday(year: int) -> dt.date:
    """Domingo de Pascua (algoritmo anónimo de Gauss, calendario gregoriano)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    el = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * el) // 451
    month, day = divmod(h + el - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def _next_monday(day: dt.date) -> dt.date:
    """El propio día si ya es lunes; si no, el lunes siguiente (ley Emiliani)."""
    return day + dt.timedelta(days=(7 - day.weekday()) % 7)


def _nth_weekday(year: int, month: int, weekday: int, nth: int) -> dt.date:
    """N-ésimo `weekday` (0=lunes) del mes; `nth=-1` es el último."""
    if nth > 0:
        first = dt.date(year, month, 1)
        offset = (weekday - first.weekday()) % 7
        return first + dt.timedelta(days=offset + 7 * (nth - 1))
    last_day = (dt.date(year, month % 12 + 1, 1) - dt.timedelta(days=1)) if month < 12 else dt.date(year, 12, 31)
    offset = (last_day.weekday() - weekday) % 7
    return last_day - dt.timedelta(days=offset)


def _merge(target: dict[dt.date, str], day: dt.date, name: str) -> None:
    """Añade el festivo al día.

    Dos celebraciones pueden caer en la misma fecha —en 2025, San Pedro y San Pablo
    trasladado y el Sagrado Corazón coinciden el lunes 30 de junio— y entonces es
    **un solo día de descanso** con dos nombres, no dos festivos. Perder uno de los
    nombres dejaría el reporte incompleto; contarlo dos veces pagaría de más.
    """
    if day in target:
        if name not in target[day]:
            target[day] = f"{target[day]} / {name}"
    else:
        target[day] = name


def _colombia(year: int) -> dict[dt.date, str]:
    easter = easter_sunday(year)
    fixed = {
        dt.date(year, 1, 1): "Año Nuevo",
        dt.date(year, 5, 1): "Día del Trabajo",
        dt.date(year, 7, 20): "Independencia de Colombia",
        dt.date(year, 8, 7): "Batalla de Boyacá",
        dt.date(year, 12, 8): "Inmaculada Concepción",
        dt.date(year, 12, 25): "Navidad",
    }
    # Fecha fija que se traslada al lunes siguiente (Ley 51 de 1983).
    movable = {
        dt.date(year, 1, 6): "Reyes Magos",
        dt.date(year, 3, 19): "San José",
        dt.date(year, 6, 29): "San Pedro y San Pablo",
        dt.date(year, 8, 15): "Asunción de la Virgen",
        dt.date(year, 10, 12): "Día de la Raza",
        dt.date(year, 11, 1): "Todos los Santos",
        dt.date(year, 11, 11): "Independencia de Cartagena",
    }
    # Ligados a la Pascua. Jueves y Viernes Santo no se trasladan; los otros tres
    # ya vienen corridos al lunes en el desplazamiento indicado.
    easter_based = {
        easter - dt.timedelta(days=3): "Jueves Santo",
        easter - dt.timedelta(days=2): "Viernes Santo",
        easter + dt.timedelta(days=43): "Ascensión del Señor",
        easter + dt.timedelta(days=64): "Corpus Christi",
        easter + dt.timedelta(days=71): "Sagrado Corazón de Jesús",
    }
    result: dict[dt.date, str] = {}
    for day, name in fixed.items():
        _merge(result, day, name)
    for day, name in movable.items():
        _merge(result, _next_monday(day), name)
    for day, name in easter_based.items():
        _merge(result, day, name)
    return result


def _observed(day: dt.date) -> dt.date:
    """Festivo federal de fecha fija en fin de semana: se observa el día hábil contiguo."""
    if day.weekday() == 5:  # sábado → viernes anterior
        return day - dt.timedelta(days=1)
    if day.weekday() == 6:  # domingo → lunes siguiente
        return day + dt.timedelta(days=1)
    return day


def _united_states(year: int) -> dict[dt.date, str]:
    fixed = {
        dt.date(year, 1, 1): "New Year's Day",
        dt.date(year, 6, 19): "Juneteenth",
        dt.date(year, 7, 4): "Independence Day",
        dt.date(year, 11, 11): "Veterans Day",
        dt.date(year, 12, 25): "Christmas Day",
    }
    weekday_based = {
        _nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        _nth_weekday(year, 2, 0, 3): "Washington's Birthday",
        _nth_weekday(year, 5, 0, -1): "Memorial Day",
        _nth_weekday(year, 9, 0, 1): "Labor Day",
        _nth_weekday(year, 10, 0, 2): "Columbus Day",
        _nth_weekday(year, 11, 3, 4): "Thanksgiving Day",
    }
    result: dict[dt.date, str] = {}
    for day, name in fixed.items():
        _merge(result, _observed(day), name)
    for day, name in weekday_based.items():
        _merge(result, day, name)
    return result


_BUILDERS = {CO: _colombia, US: _united_states}


@lru_cache(maxsize=256)
def holidays_for(country: str, year: int) -> dict[dt.date, str]:
    """{fecha: nombre} de los festivos del país en ese año."""
    builder = _BUILDERS.get((country or "").upper())
    if builder is None:
        return {}
    return builder(year)


def is_holiday(country: str, day: dt.date) -> bool:
    return day in holidays_for(country, day.year)


def holiday_name(country: str, day: dt.date) -> str | None:
    return holidays_for(country, day.year).get(day)


def is_rest_day(country: str, day: dt.date) -> bool:
    """Domingo o festivo: en Colombia es lo que dispara el recargo dominical."""
    return day.weekday() == 6 or is_holiday(country, day)
