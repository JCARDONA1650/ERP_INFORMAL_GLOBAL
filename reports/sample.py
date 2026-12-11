"""El documento de muestra del membrete: inventado de cabo a rabo.

Se podría enseñar la última nómina cerrada y se vería más real, pero entonces
la vista previa llevaría salarios de personas que existen. Para mirar cómo
queda un logo eso no hace falta, y un PDF con sueldos reales es un archivo que
acaba reenviado por correo «para que lo veas».

Los nombres son inventados y las cifras, redondas a propósito: quien mire la
muestra tiene que ver el membrete, no ponerse a comprobar la aritmética.
"""
import datetime as dt
from decimal import Decimal

from tenants.context import current_company

from .exports import Table

# Un periodo cualquiera. No se busca en la base: la muestra no depende de que
# la empresa tenga nóminas hechas.
INICIO = dt.date(2026, 12, 1)
FIN = dt.date(2026, 12, 15)

# Cifras redondas en la moneda de cada país, para que la muestra se lea igual
# de bien en pesos que en dólares.
GENTE_CO = [
    ("Ana María Restrepo", "CC 52.148.903", "120", "15", "12000", "1800000", "0", "1800000"),
    ("Carlos Andrés Mejía", "CC 79.455.120", "128", "15", "12000", "1920000", "50000", "1970000"),
    ("Jorge Iván Patiño", "CC 16.780.455", "112", "14", "12000", "1680000", "0", "1680000"),
]
GENTE_US = [
    ("Mary Johnson", "SSN ***-**-4821", "80", "10", "22.00", "1760.00", "0.00", "1760.00"),
    ("Robert Keane", "SSN ***-**-7730", "86", "10", "22.00", "1892.00", "60.00", "1952.00"),
    ("Luis Ferrer", "SSN ***-**-3318", "74", "9", "22.00", "1628.00", "0.00", "1628.00"),
]


def sample_payroll_table() -> Table:
    """Una nómina de mentira, con el membrete de verdad.

    Lleva `signed=True` porque la gracia de la muestra es ver **dónde** queda
    la firma, que es lo que más se cambia de sitio al configurarla.
    """
    empresa = current_company()
    moneda = empresa.currency if empresa else "USD"
    gente = GENTE_CO if moneda == "COP" else GENTE_US

    # Las cifras van como números, no como texto: así las formatea el mismo
    # renderizador que el documento de verdad. Como texto salían «1760.00» en
    # una muestra cuyo objetivo es precisamente ver cómo queda el documento.
    filas = [
        [nombre, documento, horas, dias, Decimal(tarifa), Decimal(base),
         Decimal(ajuste), Decimal(total), moneda, ""]
        for nombre, documento, horas, dias, tarifa, base, ajuste, total in gente
    ]
    total = sum(f[7] for f in filas)

    return Table(
        title="Nómina",
        context=[
            f"Periodo: {INICIO:%d/%m/%Y} a {FIN:%d/%m/%Y}",
            "Proyecto: Todos los proyectos",
            "Estado: Cerrado",
            "DOCUMENTO DE MUESTRA · los nombres y las cifras son inventados",
        ],
        headers=[
            "Trabajador", "Documento", "Horas", "Días", "Tarifa/h", "Base",
            "Ajuste", "Total", "Moneda", "Motivo del ajuste",
        ],
        rows=filas,
        money_cols={4, 5, 6, 7},
        totals=[["", "", "", "", "", "", f"Total a pagar ({moneda})", total, moneda, ""]],
        filename="membrete_muestra",
        currency=moneda,
        signed=True,
    )
