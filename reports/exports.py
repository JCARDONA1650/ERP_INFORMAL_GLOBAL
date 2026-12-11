"""Exportación de reportes a Excel y PDF.

Cada reporte se describe como una `Table` (título, líneas de contexto, encabezados, filas,
totales) y se renderiza con `to_xlsx` / `to_pdf`. Así el contenido se prueba sin depender
del formato de archivo.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from django.utils import timezone

from tenants.models import document_label
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table as PdfTable, TableStyle

from .letterhead import (
    canvas_numerado,
    header_flowables,
    header_tint,
    page_footer,
    signature_flowables,
)

from core.money import excel_number_format
from finance.models import ProjectExpense, ProjectIncome
from payroll.models import PayrollPeriod
from tenants.context import current_company

from .services import (
    attendance_totals,
    benefits_balance_totals,
    payroll_rows,
    payroll_totals,
)

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


@dataclass
class Table:
    title: str
    context: list[str]
    headers: list[str]
    rows: list[list]
    money_cols: set[int] = field(default_factory=set)
    totals: list[list] = field(default_factory=list)
    filename: str = "reporte"
    # Moneda del reporte: decide si las celdas llevan decimales. Por defecto la de
    # la empresa que lo pidió, porque en pesos no se muestran centavos.
    currency: str = ""
    # Si el documento lleva la firma escaneada de la empresa. **Solo la nómina**:
    # en un informe de costos una firma sobra.
    signed: bool = False

    def __post_init__(self):
        if not self.currency:
            company = current_company()
            self.currency = company.currency if company else ""


def _safe_text(value):
    """Neutraliza inyección de fórmulas: un texto que empieza con = + - @ se guarda como texto."""
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def _hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _local(dt) -> str:
    return timezone.localtime(dt).strftime("%H:%M") if dt else "—"


def _zone(value) -> str:
    return "Sin ubicación" if value is None else ("Dentro" if value else "Fuera")


# ───────────────────────── Constructores de contenido ─────────────────────────

def payroll_table(period: PayrollPeriod) -> Table:
    rows = payroll_rows(period)
    scope = period.project.name if period.project_id else "Todos los proyectos"
    totals = [
        ["", "", "", "", "", "", f"Total a pagar ({cur})", amount, cur, ""]
        for cur, amount in sorted(payroll_totals(rows).items())
    ]
    return Table(
        title="Nómina",
        context=[
            f"Periodo: {period.start_date:%d/%m/%Y} a {period.end_date:%d/%m/%Y}",
            f"Proyecto: {scope}",
            f"Estado: {'Cerrado' if not period.is_open else 'Abierto'}",
        ],
        headers=["Trabajador", "Documento", "Horas", "Días", "Tarifa/h", "Base", "Ajuste", "Total", "Moneda", "Motivo del ajuste"],
        rows=[
            [r["employee"], r["document_id"] or "", r["hours"], r["days"], r["hourly_rate"],
             r["base_amount"], r["adjustment"], r["total"], r["currency"], r["notes"]]
            for r in rows
        ],
        money_cols={4, 5, 6, 7},
        totals=totals,
        filename=f"nomina_{period.start_date:%Y%m%d}_{period.end_date:%Y%m%d}",
        signed=True,
    )


def attendance_table(rows: list[dict], date_from, date_to) -> Table:
    totals = attendance_totals(rows)
    return Table(
        title="Asistencia",
        context=[
            f"Rango: {date_from:%d/%m/%Y} a {date_to:%d/%m/%Y}",
            f"Jornadas: {len(rows)} · Horas netas totales: {_hhmm(totals['total_minutes'])} · "
            f"Pendientes de revisión: {totals['pending_review']}",
        ],
        headers=["Fecha", "Proyecto", "Trabajador", "Ingreso", "Salida", "Horas netas", "Ubicación", "Revisión", "Ajuste manual"],
        rows=[
            [r["date"].strftime("%d/%m/%Y"), r["project"], r["employee"], _local(r["check_in"]),
             _local(r["check_out"]), _hhmm(r["minutes"]), _zone(r["in_zone"]),
             "Pendiente" if r["needs_review"] else "OK", "Sí" if r["manual"] else ""]
            for r in rows
        ],
        filename=f"asistencia_{date_from:%Y%m%d}_{date_to:%Y%m%d}",
    )


def _importe(valor) -> str:
    """Un importe como se lee en un papel: 310.000 y no 310000.00."""
    numero = Decimal(valor or 0)
    entero = numero.quantize(Decimal(1), rounding=ROUND_HALF_UP)
    texto = f"{entero:,}".replace(",", ".")
    return texto


def _porcentaje(valor) -> str:
    """«12,5 %» o «0 %»: sin ceros de relleno y con el espacio delante del signo."""
    numero = Decimal(str(valor or 0)).normalize()
    if numero == numero.to_integral_value():
        numero = numero.quantize(Decimal(1))
    return f"{numero:f}".replace(".", ",") + " %"


def finance_table(project, summary: dict, by_category: dict, date_from=None, date_to=None) -> Table:
    ctx = [f"Proyecto: {project.name}"]
    if date_from or date_to:
        ctx.append(f"Rango: {date_from or '…'} a {date_to or '…'}")
    # Con separadores de miles y sin decimales de relleno: «310.000 USD» y no
    # «310000.00 USD», que es como lo guarda la base, no como se lee un
    # contrato. Lo mismo con el porcentaje: «0 %» y no «0.0%».
    contract = f"{_importe(summary['contract_value'])} {summary['contract_currency']}"
    ctx.append(
        f"Contrato: {contract}"
        + (
            f" · Facturado: {_porcentaje(summary['billed_pct'])}"
            if summary["billed_pct"] is not None
            else ""
        )
    )
    currencies = sorted(set(summary["incomes"]) | set(summary["expenses"]))
    rows: list[list] = [
        [cur, summary["incomes"].get(cur, Decimal("0.00")), summary["expenses"].get(cur, Decimal("0.00")),
         summary["balance"].get(cur, Decimal("0.00"))]
        for cur in currencies
    ]
    for (cat, cur), total in sorted(by_category.items()):
        rows.append([f"Gasto · {cat}", "", total, ""])
    return Table(
        title="Resumen financiero",
        context=ctx,
        headers=["Moneda / concepto", "Ingresos", "Gastos", "Balance"],
        rows=rows,
        money_cols={1, 2, 3},
        filename=f"finanzas_{project.slug}",
    )


MAX_LEDGER_ROWS = 10000


class LedgerTooLarge(Exception):
    """El registro supera el máximo exportable; hay que acotar el rango."""


def finance_ledger_table(project=None, date_from=None, date_to=None) -> Table:
    """Registro global de movimientos (ingresos y gastos) de todos los proyectos o de uno,
    ordenado por fecha, con totales por moneda (sin conversión)."""
    categories = dict(ProjectExpense.CATEGORY)
    entries = []
    for kind, model in (("Ingreso", ProjectIncome), ("Gasto", ProjectExpense)):
        qs = model.objects.select_related("project", "created_by")
        if project is not None:
            qs = qs.filter(project=project)
        if date_from:
            qs = qs.filter(date__gte=date_from)
        if date_to:
            qs = qs.filter(date__lte=date_to)
        for m in qs.order_by("date", "id")[: MAX_LEDGER_ROWS + 1]:
            category = categories.get(getattr(m, "category", ""), "") if kind == "Gasto" else ""
            entries.append((m.date, m.pk, [
                m.date.isoformat(), m.project.name, kind, category, m.description,
                m.currency, m.amount, m.created_by.get_username(),
            ]))
    if len(entries) > MAX_LEDGER_ROWS:
        raise LedgerTooLarge(f"El registro supera {MAX_LEDGER_ROWS} movimientos; acota el rango de fechas.")
    entries.sort(key=lambda e: (e[0], e[1]))

    totals: dict[str, dict[str, Decimal]] = {}
    for _, _, row in entries:
        bucket = totals.setdefault(row[5], {"Ingreso": Decimal("0.00"), "Gasto": Decimal("0.00")})
        bucket[row[2]] += row[6]
    total_rows = []
    for cur in sorted(totals):
        inc, exp = totals[cur]["Ingreso"], totals[cur]["Gasto"]
        total_rows += [
            ["", "", "Total ingresos", "", "", cur, inc, ""],
            ["", "", "Total gastos", "", "", cur, exp, ""],
            ["", "", "Balance", "", "", cur, inc - exp, ""],
        ]

    ctx = [f"Proyecto: {project.name}" if project is not None else "Proyectos: todos"]
    if date_from or date_to:
        ctx.append(f"Rango: {date_from or '…'} a {date_to or '…'}")
    return Table(
        title="Registro financiero",
        context=ctx,
        headers=["Fecha", "Proyecto", "Tipo", "Categoría", "Descripción", "Moneda", "Monto", "Registró"],
        rows=[row for _, _, row in entries],
        money_cols={6},
        totals=total_rows,
        filename="finanzas_global" if project is None else f"finanzas_registro_{project.slug}",
    )


def benefits_table(rows: list[dict], date_from, date_to) -> Table:
    """Lo provisionado frente a lo liquidado, por trabajador y prestación.

    La diferencia no es necesariamente un error: mientras no se pague la prima,
    todo lo provisionado del semestre aparece como diferencia. Lo que sí avisa
    es lo contrario —pagar más de lo provisionado— y el desfase que deja un
    porcentaje redondeado: provisionar el 8,33 % doce veces no llega al mes
    completo que se paga, y la diferencia se ve aquí.
    """
    totales = benefits_balance_totals(rows)
    filas_totales = [
        ["", "", f"Total · {prestacion}", provisionado, liquidado, provisionado - liquidado, moneda]
        for (prestacion, moneda), (provisionado, liquidado) in sorted(totales.items())
    ]
    return Table(
        title="Prestaciones: provisionado y liquidado",
        context=[
            f"Rango: {date_from:%d/%m/%Y} a {date_to:%d/%m/%Y}",
            "Solo entran los periodos que caben enteros dentro del rango.",
        ],
        headers=[
            "Trabajador", "Documento", "Prestación", "Provisionado", "Liquidado",
            "Diferencia", "Moneda",
        ],
        rows=[
            [r["employee"], r["document_id"], r["benefit"], r["accrued"], r["settled"],
             r["difference"], r["currency"]]
            for r in rows
        ],
        money_cols={3, 4, 5},
        totals=filas_totales,
        filename=f"prestaciones_{date_from:%Y%m%d}_{date_to:%Y%m%d}",
    )


# ───────────────────────── Certificación laboral ─────────────────────────


@dataclass
class Letter:
    """Un documento de texto, no una tabla: una carta que alguien va a firmar."""

    title: str
    paragraphs: list[str]
    facts: list[tuple[str, str]] = field(default_factory=list)
    footer: str = ""
    filename: str = "certificado"


def employment_certificate(employee, *, include_salary: bool, today=None) -> Letter:
    """Certificación laboral de un trabajador, con o sin el salario.

    El salario va aparte porque no siempre se quiere: una certificación para un
    trámite de visa o de arriendo suele pedirlo, y una para otra cosa, no. Lo
    que no se hace es inventar nada: lo que no está en la ficha no se escribe.
    """
    company = current_company()
    hoy = today or timezone.localdate()
    nombre = employee.full_name
    documento = employee.document_id or "sin documento registrado"

    if employee.hire_date and employee.termination_date:
        vinculo = (
            f"laboró en esta empresa desde el {employee.hire_date:%d/%m/%Y} "
            f"hasta el {employee.termination_date:%d/%m/%Y}"
        )
    elif employee.hire_date:
        vinculo = f"labora en esta empresa desde el {employee.hire_date:%d/%m/%Y}"
    else:
        vinculo = "labora en esta empresa"

    emisor = company.name if company else ""
    if company and company.tax_id:
        # «NIT» es colombiano. En Estados Unidos el número de la empresa es el
        # EIN, y una certificación que diga NIT allí no la acepta nadie.
        etiqueta = document_label(company.country)
        identificacion = f"{etiqueta} {company.tax_id}".strip()
        emisor += f", identificada con {identificacion},"

    hechos = [("Documento", documento)]
    if employee.position:
        hechos.append(("Cargo", employee.position))
    if employee.contract_type:
        hechos.append(("Tipo de contrato", employee.get_contract_type_display()))
    if employee.hire_date:
        hechos.append(("Fecha de ingreso", f"{employee.hire_date:%d/%m/%Y}"))
    if employee.termination_date:
        hechos.append(("Fecha de retiro", f"{employee.termination_date:%d/%m/%Y}"))
    if include_salary and employee.monthly_salary:
        etiqueta = "Salario integral mensual" if employee.integral_salary else "Salario mensual"
        hechos.append((etiqueta, f"{employee.currency or ''} {employee.monthly_salary:,.0f}".strip()))

    cargo = f", desempeñando el cargo de {employee.position}" if employee.position else ""
    return Letter(
        title="Certificación laboral",
        paragraphs=[
            f"{emisor} certifica que {nombre}, identificado(a) con documento "
            f"{documento}, {vinculo}{cargo}.",
            f"Se expide a solicitud del interesado el {hoy:%d/%m/%Y}.",
        ],
        facts=hechos,
        footer=(company.address or "") if company else "",
        filename=f"certificacion_{(employee.document_id or str(employee.pk))}",
    )


# ───────────────────────────── Renderizadores ─────────────────────────────

def _sheet_name(title: str) -> str:
    """Excel no admite : \ / ? * [ ] en el nombre de la hoja, ni más de 31 letras.

    Se corta por palabras, no a mitad de una: «Prestaciones  provisionado y li»
    —con dos espacios y la última palabra partida— se lee como un error de la
    aplicación en la pestaña de un archivo que alguien va a mandar por correo.
    """
    limpio = " ".join("".join(" " if c in r':\/?*[]' else c for c in title).split())
    if len(limpio) <= 31:
        return limpio or "Reporte"
    recortado = limpio[:31].rsplit(" ", 1)[0].rstrip(" ,;·-")
    return recortado or limpio[:31] or "Reporte"


def to_xlsx(table: Table) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = _sheet_name(table.title)

    ws.append([table.title])
    ws["A1"].font = Font(bold=True, size=14)
    for line in table.context:
        ws.append([_safe_text(line)])
    ws.append([])

    header_row = ws.max_row + 1
    ws.append(table.headers)
    for cell in ws[header_row]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="13181F")
        cell.alignment = Alignment(horizontal="center")

    def put(row):
        ws.append([
            float(v) if isinstance(v, Decimal) else _safe_text(v) for v in row
        ])
        for i in table.money_cols:
            cell = ws.cell(row=ws.max_row, column=i + 1)
            if isinstance(cell.value, float):
                cell.number_format = excel_number_format(table.currency)

    for row in table.rows:
        put(row)
    for row in table.totals:
        put(row)
        for cell in ws[ws.max_row]:
            cell.font = Font(bold=True)

    for idx, header in enumerate(table.headers, start=1):
        longest = max([len(str(header))] + [len(str(r[idx - 1])) for r in table.rows if idx - 1 < len(r)])
        ws.column_dimensions[get_column_letter(idx)].width = min(max(longest + 2, 10), 40)
    ws.freeze_panes = ws.cell(row=header_row + 1, column=1)

    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def _fmt(value, money: bool) -> str:
    if isinstance(value, Decimal):
        return f"{value:,.2f}"
    return "" if value is None else str(value)


def to_letter_pdf(letter: Letter) -> bytes:
    """Una carta en vertical: párrafos, unos datos y sitio para la firma."""
    styles = getSampleStyleSheet()
    cuerpo = styles["BodyText"]
    cuerpo.fontSize = 10.5
    cuerpo.leading = 15

    out = BytesIO()
    doc = SimpleDocTemplate(
        out, pagesize=A4, leftMargin=2.5 * cm, rightMargin=2.5 * cm,
        topMargin=2.5 * cm, bottomMargin=2.5 * cm, title=letter.title,
    )
    story = header_flowables(doc.width)
    story += [Paragraph(escape(letter.title), styles["Title"]), Spacer(1, 0.8 * cm)]
    for parrafo in letter.paragraphs:
        story += [Paragraph(escape(parrafo), cuerpo), Spacer(1, 0.4 * cm)]

    if letter.facts:
        datos = PdfTable(
            [[Paragraph(f"<b>{escape(k)}</b>", cuerpo), Paragraph(escape(v), cuerpo)]
             for k, v in letter.facts],
            colWidths=[5.5 * cm, 9.5 * cm],
        )
        datos.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story += [datos, Spacer(1, 1.6 * cm)]

    story += [
        Paragraph("_" * 40, cuerpo),
        Paragraph("Firma autorizada", cuerpo),
    ]
    if letter.footer:
        story += [Spacer(1, 0.6 * cm), Paragraph(escape(letter.footer), styles["Normal"])]
    doc.build(story, canvasmaker=canvas_numerado(page_footer(letter.title)))
    return out.getvalue()


def to_pdf(table: Table) -> bytes:
    styles = getSampleStyleSheet()
    cell_style = styles["BodyText"]
    cell_style.fontSize = 7.5
    cell_style.leading = 9

    out = BytesIO()
    doc = SimpleDocTemplate(
        out, pagesize=landscape(A4), leftMargin=1.2 * cm, rightMargin=1.2 * cm,
        topMargin=1.2 * cm, bottomMargin=1.2 * cm, title=table.title,
    )
    ancho = doc.width
    story = header_flowables(ancho)
    story.append(Paragraph(escape(table.title), styles["Title"]))
    story += [Paragraph(escape(line), styles["Normal"]) for line in table.context]
    story.append(Spacer(1, 0.4 * cm))

    def cells(row):
        return [Paragraph(escape(_fmt(v, i in table.money_cols)), cell_style) for i, v in enumerate(row)]

    data = [[Paragraph(f"<b>{escape(h)}</b>", cell_style) for h in table.headers]]
    data += [cells(r) for r in table.rows] + [cells(r) for r in table.totals]
    if len(data) == 1:
        data.append([Paragraph("Sin datos para el rango seleccionado.", cell_style)] + [""] * (len(table.headers) - 1))

    pdf_table = PdfTable(data, repeatRows=1)
    pdf_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), header_tint()),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#b8c0cc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        *[("ALIGN", (i, 1), (i, -1), "RIGHT") for i in table.money_cols],
    ]))
    story.append(pdf_table)
    if table.signed:
        story += signature_flowables(ancho)
    doc.build(story, canvasmaker=canvas_numerado(page_footer(table.title)))
    return out.getvalue()
