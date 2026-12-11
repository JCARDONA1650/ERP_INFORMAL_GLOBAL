"""El desprendible de nómina: el documento de **un** trabajador.

El reporte de nómina es una tabla con todos: sirve para la oficina, para el
banco y para el archivo, pero no se le puede entregar a nadie, porque lleva el
sueldo de todo el mundo. Esto es lo que sí se entrega: una hoja por persona,
con lo que se le pagó, de dónde sale y quién lo firma.

**Se lee de lo que quedó guardado, no se recalcula.** Es la misma regla que ya
sigue la pantalla (`payroll.models.PayrollConcept`): si el cálculo cambia el
año que viene, un desprendible impreso en diciembre tiene que seguir
explicándose igual al volver a imprimirlo.

**Lo que paga la empresa por encima del salario va aparte, debajo del neto.**
Los aportes y las provisiones son dinero que la empresa pone, no dinero que al
trabajador se le quite. Mezclarlos con las deducciones hace que alguien lea su
desprendible y crea que le descontaron el triple de lo que le descontaron: es
la pregunta que después llega por teléfono.
"""
from dataclasses import dataclass, field
from decimal import Decimal
from html import escape
from io import BytesIO

from django.utils.text import slugify
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer
from reportlab.platypus import Table as PdfTable
from reportlab.platypus import TableStyle

from core.money import decimals_for
from payroll.models import PayrollConcept, PayrollLine

from .letterhead import canvas_numerado, header_flowables, header_tint, page_footer, signature_flowables

# El orden en que se lee un desprendible: primero lo que se gana, luego lo que
# se descuenta, y solo después lo que la empresa pone por encima.
ORDEN = [
    (PayrollConcept.EARNING, "Devengado"),
    (PayrollConcept.DEDUCTION, "Deducciones"),
    (PayrollConcept.EMPLOYER, "Aportes de la empresa"),
    (PayrollConcept.PROVISION, "Provisiones"),
]
# Los dos últimos no son del trabajador: no entran en el neto.
DE_LA_EMPRESA = {PayrollConcept.EMPLOYER, PayrollConcept.PROVISION}

REGIMENES_POR_HORA = {"informal", "us_hourly"}


@dataclass
class Grupo:
    """Un bloque del desprendible: «Devengado», «Deducciones»…"""

    kind: str
    label: str
    items: list[tuple[str, str, Decimal, Decimal, str]]
    total: Decimal

    @property
    def es_de_la_empresa(self) -> bool:
        return self.kind in DE_LA_EMPRESA


@dataclass
class Payslip:
    """Lo que dice el desprendible, sin saber todavía cómo se dibuja."""

    employee_name: str
    document_id: str
    currency: str
    facts: list[tuple[str, str]] = field(default_factory=list)
    groups: list[Grupo] = field(default_factory=list)
    adjustment: Decimal = Decimal("0.00")
    adjustment_reason: str = ""
    net: Decimal = Decimal("0.00")
    filename: str = "desprendible"

    @property
    def grupos_del_trabajador(self) -> list[Grupo]:
        return [g for g in self.groups if not g.es_de_la_empresa]

    @property
    def grupos_de_la_empresa(self) -> list[Grupo]:
        return [g for g in self.groups if g.es_de_la_empresa]


def _cantidad(valor: Decimal) -> str:
    """«40» y no «40,0000»; «7,5» cuando de verdad hay media hora."""
    normalizado = valor.normalize()
    texto = f"{normalizado:f}"
    return texto if "." not in texto else texto.rstrip("0").rstrip(".")


def payslip_for(line: PayrollLine) -> Payslip:
    """El desprendible de una línea de nómina, leído de lo guardado."""
    period = line.period
    empleado = line.employee
    obra = period.project.name if period.project_id else "Todos los proyectos"

    datos = [
        ("Documento", empleado.document_id or "sin documento registrado"),
        ("Cargo", empleado.position or "—"),
        ("Periodo", f"{period.start_date:%d/%m/%Y} a {period.end_date:%d/%m/%Y}"),
        ("Proyecto", obra),
        ("Modo de liquidación", period.get_regime_display()),
        ("Estado", "Cerrado" if not period.is_open else "Abierto"),
    ]
    # Horas y días solo donde el pago sale de ellas: en una prima o en una
    # nómina mensual, «Horas: 00:00» es una línea que confunde y no informa.
    if period.regime in REGIMENES_POR_HORA:
        datos.append(("Horas trabajadas", line.hours_hhmm))
        datos.append(("Días trabajados", str(line.days)))

    partidas = list(line.concepts.select_related("concept"))
    grupos = []
    for kind, label in ORDEN:
        items = [
            (p.concept.name, _cantidad(p.quantity), p.rate, p.amount, p.detail)
            for p in partidas
            if p.concept.kind == kind
        ]
        if items:
            grupos.append(
                Grupo(kind=kind, label=label, items=items, total=sum(i[3] for i in items))
            )

    return Payslip(
        employee_name=empleado.full_name,
        document_id=empleado.document_id or "",
        currency=line.currency,
        facts=datos,
        groups=grupos,
        adjustment=line.adjustment,
        adjustment_reason=line.notes,
        net=line.total,
        # El nombre del archivo sigue el idioma de la empresa. El contenido
        # del desprendible va en español a propósito, pero el nombre se ve en
        # la carpeta de descargas, junto a los demás, y ahí ya decía «payslip»
        # el que se baja suelto y «desprendible» el que venía dentro del zip.
        filename=(
            f"{_prefijo_desprendible(period.company)}"
            f"_{slugify(empleado.full_name) or empleado.pk}"
            f"_{period.start_date:%Y%m%d}_{period.end_date:%Y%m%d}"
        ),
    )


def _prefijo_desprendible(company) -> str:
    return "payslip" if getattr(company, "language", "") == "en" else "desprendible"


def _dinero(valor: Decimal, moneda: str) -> str:
    """«1.800.000» en pesos y «1,760.00» en dólares: el peso no se parte."""
    return f"{valor:,.{decimals_for(moneda)}f}"


def _estilos():
    hojas = getSampleStyleSheet()
    normal = ParagraphStyle("DespNormal", parent=hojas["Normal"], fontSize=8.5, leading=10.5)
    return {
        "titulo": ParagraphStyle(
            "DespTitulo", parent=hojas["Normal"], fontName="Helvetica-Bold",
            fontSize=14, leading=17, spaceAfter=2,
        ),
        "nombre": ParagraphStyle(
            "DespNombre", parent=hojas["Normal"], fontName="Helvetica-Bold",
            fontSize=11, leading=14,
        ),
        "normal": normal,
        "etiqueta": ParagraphStyle("DespEtiqueta", parent=normal, textColor=colors.HexColor("#55606c")),
        "detalle": ParagraphStyle("DespDetalle", parent=normal, fontSize=7.5, leading=9,
                                  textColor=colors.HexColor("#55606c")),
        "num": ParagraphStyle("DespNum", parent=normal, alignment=TA_RIGHT),
        "grupo": ParagraphStyle("DespGrupo", parent=normal, fontName="Helvetica-Bold"),
        "grupo_num": ParagraphStyle("DespGrupoNum", parent=normal, fontName="Helvetica-Bold",
                                    alignment=TA_RIGHT),
        "nota": ParagraphStyle("DespNota", parent=normal, fontSize=7.5, leading=10,
                               textColor=colors.HexColor("#55606c")),
    }


def _ficha(slip: Payslip, estilos, ancho: float) -> PdfTable:
    """Los datos de quien cobra, en dos columnas."""
    filas = []
    for i in range(0, len(slip.facts), 2):
        pareja = slip.facts[i:i + 2]
        celda = []
        for etiqueta, valor in pareja:
            celda += [
                Paragraph(escape(etiqueta), estilos["etiqueta"]),
                Paragraph(escape(str(valor)), estilos["normal"]),
            ]
        if len(pareja) == 1:
            celda += ["", ""]
        filas.append(celda)

    tabla = PdfTable(filas, colWidths=[ancho * 0.22, ancho * 0.28] * 2)
    tabla.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
    ]))
    return tabla


def _tabla_de_partidas(grupos, slip: Payslip, estilos, ancho: float) -> PdfTable:
    """Concepto, cantidad, tarifa e importe. Un subtotal por bloque."""
    cabecera = [
        Paragraph("<b>Concepto</b>", estilos["normal"]),
        Paragraph("<b>Cantidad</b>", estilos["num"]),
        Paragraph("<b>Tarifa</b>", estilos["num"]),
        Paragraph("<b>Importe</b>", estilos["num"]),
    ]
    filas = [cabecera]
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), header_tint()),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#b8c0cc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]

    for grupo in grupos:
        fila = len(filas)
        filas.append([
            Paragraph(escape(grupo.label), estilos["grupo"]), "", "",
            Paragraph(_dinero(grupo.total, slip.currency), estilos["grupo_num"]),
        ])
        estilo += [
            ("SPAN", (0, fila), (2, fila)),
            ("BACKGROUND", (0, fila), (-1, fila), colors.HexColor("#eef1f5")),
        ]
        for nombre, cantidad, tarifa, importe, detalle in grupo.items:
            concepto = [Paragraph(escape(nombre), estilos["normal"])]
            if detalle:
                concepto.append(Paragraph(escape(detalle), estilos["detalle"]))
            filas.append([
                concepto,
                Paragraph(cantidad, estilos["num"]),
                Paragraph(_dinero(tarifa, slip.currency), estilos["num"]),
                Paragraph(_dinero(importe, slip.currency), estilos["num"]),
            ])

    # Las filas de reportlab traen 6 pt arriba y abajo: en quince partidas eso
    # es un tercio de página de aire, y lo que se busca es que quepa en una.
    estilo += [
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]
    tabla = PdfTable(filas, colWidths=[ancho * 0.46, ancho * 0.14, ancho * 0.18, ancho * 0.22],
                     repeatRows=1)
    tabla.setStyle(TableStyle(estilo))
    return tabla


def _totales(slip: Payslip, estilos, ancho: float) -> PdfTable:
    """El neto, que es lo primero que mira quien recibe el papel."""
    filas = []
    if slip.adjustment:
        filas.append(("Ajuste", _dinero(slip.adjustment, slip.currency), False))
    filas.append((f"Neto a pagar ({slip.currency})", _dinero(slip.net, slip.currency), True))

    datos = [
        [
            Paragraph(f"<b>{escape(etiqueta)}</b>" if fuerte else escape(etiqueta), estilos["normal"]),
            Paragraph(f"<b>{valor}</b>" if fuerte else valor, estilos["num"]),
        ]
        for etiqueta, valor, fuerte in filas
    ]
    tabla = PdfTable(datos, colWidths=[ancho * 0.56, ancho * 0.22], hAlign="RIGHT")
    tabla.setStyle(TableStyle([
        ("LINEABOVE", (0, len(datos) - 1), (-1, len(datos) - 1), 1, colors.HexColor("#13181f")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tabla


def to_payslip_pdf(slip: Payslip) -> bytes:
    """El desprendible en vertical, con el membrete y la firma de la empresa."""
    estilos = _estilos()
    out = BytesIO()
    doc = SimpleDocTemplate(
        out, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=1.6 * cm, bottomMargin=1.6 * cm,
        title=f"Desprendible de nómina · {slip.employee_name}",
    )
    ancho = doc.width

    story = header_flowables(ancho)
    story += [
        Paragraph("Desprendible de nómina", estilos["titulo"]),
        Paragraph(escape(slip.employee_name), estilos["nombre"]),
        Spacer(1, 0.25 * cm),
        _ficha(slip, estilos, ancho),
        Spacer(1, 0.4 * cm),
    ]

    propios = slip.grupos_del_trabajador
    if propios:
        story.append(_tabla_de_partidas(propios, slip, estilos, ancho))
    else:
        # Pasa de verdad: una línea que se quedó sin asistencia pero conserva un
        # ajuste. El documento tiene que salir igual y decir por qué va vacío.
        story.append(Paragraph(
            "Sin partidas calculadas en este periodo.", estilos["normal"]
        ))

    story += [Spacer(1, 0.4 * cm), _totales(slip, estilos, ancho)]

    # Después del total y no antes: primero se lee cuánto, y entonces por qué.
    if slip.adjustment and slip.adjustment_reason:
        story += [
            Spacer(1, 0.25 * cm),
            Paragraph(
                f"<b>Motivo del ajuste:</b> {escape(slip.adjustment_reason)}", estilos["normal"]
            ),
        ]

    de_la_empresa = slip.grupos_de_la_empresa
    if de_la_empresa:
        story += [
            Spacer(1, 0.5 * cm),
            # El encabezado y la nota van pegados a su tabla: separarlos de ella
            # en un salto de página deja la tabla sola y sin explicación, que es
            # justo la lectura que esto viene a evitar.
            KeepTogether([
                Paragraph("Lo que la empresa paga por encima del salario", estilos["grupo"]),
                Paragraph(
                    "No se descuenta de lo que se le paga: es costo de la empresa. "
                    "Se detalla aquí para que el pago se pueda comprobar entero.",
                    estilos["nota"],
                ),
                Spacer(1, 0.2 * cm),
                _tabla_de_partidas(de_la_empresa, slip, estilos, ancho),
            ]),
        ]

    story += signature_flowables(ancho)
    doc.build(story, canvasmaker=canvas_numerado(page_footer("Desprendible de nómina")))
    return out.getvalue()
