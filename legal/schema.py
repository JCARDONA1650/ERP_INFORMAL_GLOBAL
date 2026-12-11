"""Qué valores legales se pueden editar en cada país, y cómo.

El formulario de «Parámetros legales» se dibuja a partir de esto: añadir un valor
nuevo es añadir una línea aquí, sin tocar la pantalla ni la API.

Los porcentajes se guardan **como se escriben** (8,5 y no 0,085). Quien los
teclea los conoce así, y un 0,085 mal puesto no salta a la vista mientras que un
850 sí. La conversión a fracción la hace `legal.services.get_rate`, en un sitio.

Las cifras que dependen del año —salario mínimo, auxilio de transporte— no
tienen valor por defecto a propósito: inventarlas sería peor que dejarlas
vacías, porque un número plausible pero viejo no se nota hasta que alguien
cobra de menos.
"""
from dataclasses import dataclass, field as dc_field
from decimal import Decimal, InvalidOperation

MONEY = "money"
PERCENT = "percent"
MULTIPLIER = "multiplier"  # 1.5 = una vez y media; no es un porcentaje
HOURS = "hours"
TIME = "time"
INTEGER = "integer"
BOOLEAN = "boolean"
TEXT = "text"


# Tope por defecto de un porcentaje: por encima de 100 casi siempre es una
# fracción mal puesta. Los recargos son la excepción —un recargo del 150 % sobre
# la hora ordinaria es legal y corriente—, así que declaran el suyo.
TOPE_PORCENTAJE = Decimal(100)
TOPE_RECARGO = Decimal(300)


@dataclass(frozen=True)
class Field:
    """Un valor editable."""

    path: str
    label: str
    kind: str
    group: str
    help: str = ""
    required: bool = True
    # Solo para porcentajes. Nulo = el tope por defecto.
    maximum: Decimal | None = None

    def as_dict(self) -> dict:
        return {
            "path": self.path,
            "label": self.label,
            "kind": self.kind,
            "group": self.group,
            "help": self.help,
            "required": self.required,
            "maximum": str(self.maximum) if self.maximum is not None else None,
        }


# ───────────────── Colombia ─────────────────
# Código Sustantivo del Trabajo, Ley 2101 de 2021 (jornada) y Ley 2466 de 2025
# (recargos y hora nocturna). Las cifras del año las carga el área de nómina.

COLOMBIA = [
    Field("smmlv", "Salario mínimo mensual (SMMLV)", MONEY, "Bases del año",
          "Valor del año en curso. Lo fija el decreto de salario mínimo."),
    Field("auxilio_transporte", "Auxilio de transporte", MONEY, "Bases del año",
          "Se paga a quien devengue hasta 2 SMMLV."),

    Field("jornada_semanal_horas", "Jornada semanal (horas)", HOURS, "Jornada",
          "Ley 2101 de 2021: 44 h desde julio de 2025 y 42 h desde julio de 2026."),
    Field("jornada_diaria_horas", "Jornada diaria (horas)", HOURS, "Jornada",
          "A partir de aquí la hora es extra. Si se deja vacío, la semanal dividida entre 6.",
          required=False),
    Field("hora_nocturna_desde", "La noche empieza a las", TIME, "Jornada",
          "Ley 2466 de 2025."),
    Field("hora_nocturna_hasta", "La noche termina a las", TIME, "Jornada"),

    # Son recargos **sobre** la hora ordinaria, no partes de ella: la extra
    # dominical nocturna es del 150 % y tiene que poder escribirse.
    Field("recargos.nocturno", "Recargo nocturno", PERCENT, "Recargos y horas extra",
          maximum=TOPE_RECARGO),
    Field("recargos.extra_diurna", "Hora extra diurna", PERCENT, "Recargos y horas extra",
          maximum=TOPE_RECARGO),
    Field("recargos.extra_nocturna", "Hora extra nocturna", PERCENT, "Recargos y horas extra",
          maximum=TOPE_RECARGO),
    Field("recargos.dominical_festivo", "Dominical y festivo", PERCENT, "Recargos y horas extra",
          "Ley 2466 de 2025: sube por etapas hasta 2027. Usa el del año que liquidas. "
          "La hora extra en domingo o festivo se compone con este y con el de la extra: "
          "no se carga aparte.",
          maximum=TOPE_RECARGO),

    Field("seguridad_social.salud.empleado", "Salud · empleado", PERCENT, "Seguridad social"),
    Field("seguridad_social.salud.empleador", "Salud · empleador", PERCENT, "Seguridad social"),
    Field("seguridad_social.pension.empleado", "Pensión · empleado", PERCENT, "Seguridad social"),
    Field("seguridad_social.pension.empleador", "Pensión · empleador", PERCENT, "Seguridad social"),
    Field("seguridad_social.fsp.desde_smmlv", "FSP desde (SMMLV)", INTEGER, "Seguridad social",
          "Fondo de Solidaridad Pensional: a partir de cuántos salarios mínimos aplica.",
          required=False),
    Field("seguridad_social.fsp.tasa", "FSP · tasa", PERCENT, "Seguridad social", required=False),

    Field("arl.clase_i", "ARL clase I", PERCENT, "Riesgos laborales (ARL)", required=False),
    Field("arl.clase_ii", "ARL clase II", PERCENT, "Riesgos laborales (ARL)", required=False),
    Field("arl.clase_iii", "ARL clase III", PERCENT, "Riesgos laborales (ARL)", required=False),
    Field("arl.clase_iv", "ARL clase IV", PERCENT, "Riesgos laborales (ARL)", required=False),
    Field("arl.clase_v", "ARL clase V", PERCENT, "Riesgos laborales (ARL)",
          "La construcción suele ir en clase V."),

    Field("parafiscales.sena", "SENA", PERCENT, "Parafiscales"),
    Field("parafiscales.icbf", "ICBF", PERCENT, "Parafiscales"),
    Field("parafiscales.caja_compensacion", "Caja de compensación", PERCENT, "Parafiscales"),
    Field("exoneracion_114_1.aplica", "Aplica la exoneración del art. 114-1 ET", BOOLEAN,
          "Parafiscales",
          "Exonera de SENA, ICBF y salud del empleador por debajo del tope.", required=False),
    Field("exoneracion_114_1.tope_smmlv", "Tope de la exoneración (SMMLV)", INTEGER,
          "Parafiscales", required=False),

    Field("prestaciones.prima", "Prima de servicios", PERCENT, "Prestaciones"),
    Field("prestaciones.cesantias", "Cesantías", PERCENT, "Prestaciones"),
    Field("prestaciones.intereses_cesantias", "Intereses de cesantías (anual)", PERCENT,
          "Prestaciones"),
    Field("prestaciones.vacaciones", "Vacaciones", PERCENT, "Prestaciones"),

    Field("topes.ibc_minimo_smmlv", "IBC mínimo (SMMLV)", INTEGER, "Topes", required=False),
    Field("topes.ibc_maximo_smmlv", "IBC máximo (SMMLV)", INTEGER, "Topes", required=False),
    Field("topes.salario_integral_smmlv", "Salario integral mínimo (SMMLV)", INTEGER, "Topes",
          "Artículo 132 del CST: no baja de 10 SMMLV más el factor prestacional, que no "
          "baja del 30 %. En total, 13.",
          required=False),
]

# ───────────────── Estados Unidos ─────────────────
# Fair Labor Standards Act (29 U.S.C. §207) y salario mínimo estatal.

ESTADOS_UNIDOS = [
    Field("overtime.weekly_threshold_hours", "Horas semanales antes de la extra", HOURS,
          "Horas extra (FLSA)"),
    Field("overtime.multiplier", "Multiplicador de la hora extra", MULTIPLIER,
          "Horas extra (FLSA)", "1.5 significa una vez y media la tarifa ordinaria."),
    Field("overtime.workweek_starts_on", "La semana laboral empieza el", INTEGER,
          "Horas extra (FLSA)", "0 = lunes … 6 = domingo. La FLSA deja elegirlo si es fijo.",
          required=False),

    Field("minimum_wage.federal", "Salario mínimo federal", MONEY, "Salario mínimo"),
    Field("minimum_wage.default_state", "Estado aplicable", TEXT, "Salario mínimo",
          "Código del estado, por ejemplo FL.", required=False),
    Field("minimum_wage.by_state.FL", "Salario mínimo de Florida", MONEY, "Salario mínimo"),
]

COUNTRY_FIELDS: dict[str, list[Field]] = {
    "CO": COLOMBIA,
    "US": ESTADOS_UNIDOS,
}


def fields_for(country: str) -> list[Field]:
    return COUNTRY_FIELDS.get((country or "").upper(), [])


def groups_for(country: str) -> list[str]:
    """Grupos en el orden en que se declararon, sin repetir."""
    vistos: list[str] = []
    for campo in fields_for(country):
        if campo.group not in vistos:
            vistos.append(campo.group)
    return vistos


def schema_for(country: str) -> list[dict]:
    return [campo.as_dict() for campo in fields_for(country)]


# ───────────────── lectura y escritura por ruta ─────────────────


def read_path(values: dict, path: str):
    actual = values
    for parte in path.split("."):
        if not isinstance(actual, dict) or parte not in actual:
            return None
        actual = actual[parte]
    return actual


def write_path(values: dict, path: str, value) -> None:
    partes = path.split(".")
    actual = values
    for parte in partes[:-1]:
        siguiente = actual.get(parte)
        if not isinstance(siguiente, dict):
            siguiente = {}
            actual[parte] = siguiente
        actual = siguiente
    actual[partes[-1]] = value


def clear_path(values: dict, path: str) -> None:
    """Quita el valor para que vuelva a heredarse el oficial."""
    partes = path.split(".")
    actual = values
    for parte in partes[:-1]:
        actual = actual.get(parte)
        if not isinstance(actual, dict):
            return
    actual.pop(partes[-1], None)


# ───────────────── validación ─────────────────


@dataclass
class ValidationResult:
    values: dict = dc_field(default_factory=dict)
    errors: dict = dc_field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors


def _numero(raw, *, minimo=None, maximo=None):
    try:
        numero = Decimal(str(raw).strip().replace(",", "."))
    except (InvalidOperation, AttributeError, ValueError):
        return None, "Escribe un número."
    if numero < 0:
        return None, "No puede ser negativo."
    if minimo is not None and numero < minimo:
        return None, f"No puede ser menor que {minimo}."
    if maximo is not None and numero > maximo:
        return None, f"No puede ser mayor que {maximo}."
    return numero, None


def _valida_campo(campo: Field, raw):
    """Devuelve `(valor_guardable, error)`."""
    if campo.kind == BOOLEAN:
        return bool(raw), None

    if campo.kind == TEXT:
        texto = str(raw).strip().upper()
        return (texto, None) if texto else (None, "No puede quedar vacío.")

    if campo.kind == TIME:
        texto = str(raw).strip()
        partes = texto.split(":")
        if len(partes) != 2 or not all(p.isdigit() for p in partes):
            return None, "Usa el formato HH:MM."
        hora, minuto = int(partes[0]), int(partes[1])
        if not (0 <= hora <= 23 and 0 <= minuto <= 59):
            return None, "Hora fuera de rango."
        return f"{hora:02d}:{minuto:02d}", None

    if campo.kind == INTEGER:
        numero, error = _numero(raw)
        if error:
            return None, error
        if numero != numero.to_integral_value():
            return None, "Tiene que ser un número entero."
        return str(int(numero)), None

    if campo.kind == PERCENT:
        numero, error = _numero(raw, maximo=campo.maximum or TOPE_PORCENTAJE)
        return (None, error) if error else (str(numero), None)

    numero, error = _numero(raw)
    return (None, error) if error else (str(numero), None)


def validate(country: str, entrada: dict) -> ValidationResult:
    """Comprueba y normaliza lo que llega del formulario.

    Solo se guardan las rutas declaradas en el esquema: así nadie mete valores
    que la nómina no sabe leer, y un error de tecleo no pasa callado.
    """
    resultado = ValidationResult()
    por_ruta = {campo.path: campo for campo in fields_for(country)}

    for ruta, raw in (entrada or {}).items():
        campo = por_ruta.get(ruta)
        if campo is None:
            resultado.errors[ruta] = "Este valor no existe para este país."
            continue
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            continue  # vacío = se hereda el oficial
        valor, error = _valida_campo(campo, raw)
        if error:
            resultado.errors[ruta] = error
        else:
            write_path(resultado.values, ruta, valor)

    return resultado


def missing_required(country: str, values: dict) -> list[str]:
    """Rutas obligatorias que siguen sin valor. La nómina avisa, no se detiene."""
    return [
        campo.path
        for campo in fields_for(country)
        if campo.required and read_path(values, campo.path) in (None, "")
    ]
