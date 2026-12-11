"""Qué pide cada país en la ficha de una máquina.

Mismo patrón que los parámetros legales de la nómina: el formulario se dibuja
leyendo esto, y añadir un dato es añadir una línea aquí. Lo que cambia de un
país a otro no son columnas de la tabla —una empresa de Florida no tiene por
qué cargar con las casillas del RUNT—, sino claves dentro de `country_data`.

La aplicación **registra y avisa**. No calcula impuestos ni decide si algo es
deducible: eso lo dice el contador.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

TEXT = "text"
DATE = "date"
NUMBER = "number"
BOOLEAN = "boolean"


@dataclass(frozen=True)
class AssetField:
    key: str
    label: str
    kind: str
    group: str
    help: str = ""

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "kind": self.kind,
            "group": self.group,
            "help": self.help,
        }


# ───────────────── Colombia ─────────────────
# Resolución 12335 de 2012 y Resolución 1068 de 2015 (registro de maquinaria en
# el RUNT), Decreto 723 de 2014 (GPS) y artículo 137 del Estatuto Tributario.

COLOMBIA = [
    AssetField("runt_codigo", "Código del RUNT (RNMA)", TEXT, "Registro",
               "La maquinaria autopropulsada se inscribe en el RUNT."),
    AssetField("tarjeta_registro", "Tarjeta de registro", TEXT, "Registro"),
    AssetField("organismo_transito", "Organismo de tránsito", TEXT, "Registro"),
    AssetField("placa", "Placa", TEXT, "Registro"),
    AssetField("gps_proveedor", "Proveedor del GPS", TEXT, "GPS"),
    AssetField("gps_imei", "IMEI o serial del GPS", TEXT, "GPS"),
    AssetField("soat_numero", "Número del SOAT", TEXT, "SOAT",
               "Solo si la máquina circula por vía pública."),
    AssetField("soat_aseguradora", "Aseguradora del SOAT", TEXT, "SOAT"),
    AssetField("importacion_declaracion", "Declaración de importación", TEXT, "Importación"),
    AssetField("importacion_fecha", "Fecha de importación", DATE, "Importación"),
    AssetField("iva_pagado", "IVA pagado", NUMBER, "Impuestos",
               "Para el costo del activo y el descuento en renta, si se tomó."),
    AssetField("depreciacion_anual_pct", "Depreciación anual (%)", NUMBER, "Impuestos",
               "El artículo 137 del ET topa la maquinaria en el 10 % anual."),
]

# ───────────────── Estados Unidos ─────────────────
# La maquinaria de obra que no circula no lleva título (FLHSMV RS-66): lo que
# prueba la propiedad es el «bill of sale» y el serial. Lo que sí hay cada año
# es la declaración DR-405 de bienes muebles ante el condado.

ESTADOS_UNIDOS = [
    AssetField("bill_of_sale", "Bill of sale", TEXT, "Propiedad",
               "Sin título, es la prueba de propiedad."),
    AssetField("titled", "¿Lleva título y placa?", BOOLEAN, "Propiedad",
               "Un camión o un tráiler sí; una retroexcavadora de obra, no."),
    AssetField("dr405_county", "Condado de la DR-405", TEXT, "Declaración DR-405"),
    AssetField("dr405_account", "Número de cuenta", TEXT, "Declaración DR-405"),
    AssetField("dr405_year", "Último año declarado", NUMBER, "Declaración DR-405",
               "Se presenta antes del 1.º de abril."),
    AssetField("sales_tax", "Sales tax pagado", NUMBER, "Impuestos",
               "Entra en el costo del activo."),
    AssetField("macrs_class", "Clase MACRS", TEXT, "Impuestos",
               "La construcción suele ir en la clase 15.0. Lo decide el contador."),
    AssetField("section_179", "¿Se dedujo por Section 179 o bonus?", BOOLEAN, "Impuestos"),
]

COUNTRY_FIELDS: dict[str, list[AssetField]] = {
    "CO": COLOMBIA,
    "US": ESTADOS_UNIDOS,
}


def fields_for(country: str) -> list[AssetField]:
    return COUNTRY_FIELDS.get((country or "").upper(), [])


def schema_for(country: str) -> list[dict]:
    return [campo.as_dict() for campo in fields_for(country)]


def groups_for(country: str) -> list[str]:
    vistos: list[str] = []
    for campo in fields_for(country):
        if campo.group not in vistos:
            vistos.append(campo.group)
    return vistos


def _numero(crudo) -> str:
    """El número tal como se escribió, sin decimales de adorno.

    `float` devolvía «10.0» para un 10 que se tecleó entero, y así volvía al
    formulario cada vez que se abría la ficha: la depreciación del 10 % se leía
    como si alguien hubiera escrito un decimal. Con `Decimal` se guarda «10» y
    «7,5» se guarda «7.5», que es lo que se escribió en los dos casos.
    """
    try:
        valor = Decimal(str(crudo).replace(",", ".").strip())
    except InvalidOperation as exc:
        raise ValueError(str(crudo)) from exc
    if not valor.is_finite():
        raise ValueError(str(crudo))
    # `normalize()` deja 1E+1 para los enteros redondos: se vuelve a fijo.
    return format(valor.normalize(), "f")


def clean_country_data(country: str, datos: dict) -> tuple[dict, dict]:
    """Devuelve `(valores, errores)`.

    Solo se guardan las claves del país: así nadie mete un dato que la ficha no
    sabe leer, y un error de tecleo no pasa callado.
    """
    porClave = {campo.key: campo for campo in fields_for(country)}
    valores: dict = {}
    errores: dict = {}

    for clave, crudo in (datos or {}).items():
        campo = porClave.get(clave)
        if campo is None:
            errores[clave] = "Este dato no existe para este país."
            continue
        if crudo is None or (isinstance(crudo, str) and not crudo.strip()):
            continue  # vacío = no se guarda
        if campo.kind == BOOLEAN:
            valores[clave] = bool(crudo)
        elif campo.kind == NUMBER:
            try:
                valores[clave] = _numero(crudo)
            except (ArithmeticError, ValueError):
                errores[clave] = (
                    "Escribe un número, con coma o con punto. Por ejemplo: 7,5."
                )
        elif campo.kind == DATE:
            texto = str(crudo).strip()
            try:
                import datetime as dt

                dt.date.fromisoformat(texto)
            except ValueError:
                errores[clave] = "Escribe una fecha con el formato AAAA-MM-DD."
            else:
                valores[clave] = texto
        else:
            valores[clave] = str(crudo).strip()

    return valores, errores
