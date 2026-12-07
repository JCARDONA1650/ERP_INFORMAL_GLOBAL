"""Cómo se dibuja el membrete. Un solo sitio, no uno por reporte.

Si cada reporte se pintara su propia cabecera, en tres meses habría cuatro
membretes distintos y el día que cambie el logo habría que tocar cuatro
archivos. Aquí se arman la cabecera, el pie y la firma, y los renderizadores
de `exports.py` los reciben hechos.

**Nada de esto puede impedir que el documento salga.** Si el logo está roto o
pesa de más, se dibuja sin logo: un reporte que no se descarga es peor que uno
sin membrete.
"""
import logging
from html import escape
from io import BytesIO

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Image, KeepTogether, Paragraph, Spacer, Table, TableStyle

from tenants.context import current_company

from .models import for_company

logger = logging.getLogger(__name__)

ALTO_LOGO = 1.5 * cm
ANCHO_LOGO = 3.6 * cm
ALTO_FIRMA = 1.6 * cm
ANCHO_FIRMA = 4.5 * cm

COLOR_POR_DEFECTO = colors.HexColor("#2F6FB0")


def _color(plantilla) -> colors.Color:
    if plantilla is None:
        return COLOR_POR_DEFECTO
    try:
        return colors.HexColor(plantilla.accent_color)
    except (ValueError, AttributeError):
        return COLOR_POR_DEFECTO


def _imagen(campo, ancho, alto):
    """La imagen, o nada si no se puede dibujar.

    Se lee entera a memoria una sola vez. `ImageReader` la abre de verdad para
    medirla, así una imagen rota o un archivo que ya no está se descubren aquí
    y no a mitad de `doc.build()`, cuando ya no hay documento que salvar; y el
    mismo contenido se le pasa a `Image`, que **no admite el lector**: quiere
    una ruta o un archivo, y con el lector revienta. No se vuelve a ir al disco
    porque el archivo puede estar en un almacenamiento remoto.
    """
    if not campo:
        return None
    try:
        with campo.open("rb") as archivo:
            datos = BytesIO(archivo.read())
        lector = ImageReader(datos)
        ancho_px, alto_px = lector.getSize()
        if not ancho_px or not alto_px:
            return None
        escala = min(ancho / ancho_px, alto / alto_px)
        datos.seek(0)
        return Image(datos, width=ancho_px * escala, height=alto_px * escala)
    except Exception:  # archivo perdido, formato raro, permisos…
        logger.warning("No se pudo leer una imagen del membrete", exc_info=True)
        return None


def _estilos():
    hojas = getSampleStyleSheet()
    return {
        "empresa": ParagraphStyle(
            "MembreteEmpresa", parent=hojas["Normal"], fontName="Helvetica-Bold",
            fontSize=12, leading=14,
        ),
        "linea": ParagraphStyle(
            "MembreteLinea", parent=hojas["Normal"], fontSize=7.5, leading=9.5,
            textColor=colors.HexColor("#55606c"),
        ),
        "pie": ParagraphStyle(
            "MembretePie", parent=hojas["Normal"], fontSize=7, leading=8.5,
            textColor=colors.HexColor("#55606c"),
        ),
        "firma": ParagraphStyle(
            "MembreteFirma", parent=hojas["Normal"], fontSize=8.5, leading=11,
            alignment=TA_CENTER,
        ),
    }


def header_flowables(ancho: float) -> list:
    """El bloque de arriba: logo, nombre de la empresa y sus datos.

    Sin plantilla configurada devuelve una lista vacía y el documento sale
    como salía antes de esta fase.
    """
    empresa = current_company()
    plantilla = for_company(empresa)
    if plantilla is None or empresa is None:
        return []

    estilos = _estilos()
    texto = [Paragraph(escape(empresa.name), estilos["empresa"])]
    texto += [Paragraph(escape(l), estilos["linea"]) for l in plantilla.lineas()]

    logo = _imagen(plantilla.logo, ANCHO_LOGO, ALTO_LOGO)
    if logo is None:
        bloque = Table([[texto]], colWidths=[ancho])
    else:
        bloque = Table([[logo, texto]], colWidths=[ANCHO_LOGO + 0.4 * cm, ancho - ANCHO_LOGO - 0.4 * cm])

    bloque.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 0), (-1, -1), 1.2, _color(plantilla)),
            ]
        )
    )
    return [bloque, Spacer(1, 0.35 * cm)]


def signature_flowables(ancho: float) -> list:
    """La firma, **solo para la nómina**. En los demás reportes no se llama.

    Una firma escaneada en un desprendible es lo normal; en un informe de
    costos, sobra. Y no es una firma digital: no tiene validez de tal.
    """
    plantilla = for_company(current_company())
    if plantilla is None or not plantilla.show_signature_in_payroll:
        return []
    if not plantilla.firma_lista:
        return []

    estilos = _estilos()
    # Sin imagen queda la raya sola: el sitio donde se firma a mano.
    firma = _imagen(plantilla.signature_image, ANCHO_FIRMA, ALTO_FIRMA)
    celdas = [[firma or Spacer(1, ALTO_FIRMA)], ["_" * 28]]
    if plantilla.signature_name:
        celdas.append([Paragraph(escape(plantilla.signature_name), estilos["firma"])])
    if plantilla.signature_title:
        celdas.append([Paragraph(escape(plantilla.signature_title), estilos["firma"])])

    bloque = Table(celdas, colWidths=[ANCHO_FIRMA + 1 * cm], hAlign="RIGHT")
    bloque.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]
        )
    )
    # De una pieza: la raya en una página y el cargo en la siguiente es lo que
    # pasa cuando el documento termina justo al borde, y deja una hoja suelta
    # con un nombre suelto.
    return [Spacer(1, 1 * cm), KeepTogether([bloque])]


def header_tint() -> colors.Color:
    """El fondo de la fila de encabezados: el color de acento, muy aguado.

    El color entero detrás de un texto negro no se lee. Lo que se quiere es que
    la tabla sepa a la empresa, no que grite.
    """
    acento = _color(for_company(current_company()))
    mezcla = 0.14
    return colors.Color(
        1 - (1 - acento.red) * mezcla,
        1 - (1 - acento.green) * mezcla,
        1 - (1 - acento.blue) * mezcla,
    )


def page_footer(titulo: str):
    """Lo que se dibuja al pie de cada página: de dónde salió y «2 de 3».

    La numeración no estaba, y en un documento que se imprime hace falta: una
    hoja suelta sin ella no dice de dónde viene ni cuántas faltan.
    """
    empresa = current_company()
    plantilla = for_company(empresa)
    pie = (plantilla.footer_text if plantilla else "") or ""
    if not pie:
        pie = f"{empresa.name} · {titulo}" if empresa else titulo
    hoy = timezone.localdate()

    def dibujar(lienzo, total_paginas: int) -> None:
        lienzo.saveState()
        lienzo.setFont("Helvetica", 7)
        lienzo.setFillColor(colors.HexColor("#55606c"))
        ancho = lienzo._pagesize[0]
        y = 0.75 * cm
        lienzo.drawString(1.2 * cm, y, pie[:120])
        lienzo.drawRightString(
            ancho - 1.2 * cm,
            y,
            f"{hoy:%d/%m/%Y} · {lienzo.getPageNumber()} de {total_paginas}",
        )
        lienzo.restoreState()

    return dibujar


class _CanvasNumerado(canvas.Canvas):
    """Un lienzo que sabe cuántas páginas hubo al final.

    «Página 2» no dice nada; «2 de 3» sí. Para escribir el total hay que
    conocerlo, y solo se conoce cuando el documento está armado: por eso las
    páginas se guardan y se escriben todas al cerrar.
    """

    def __init__(self, *args, pie=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._paginas = []
        self._pie = pie

    def showPage(self):
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._paginas)
        for estado in self._paginas:
            self.__dict__.update(estado)
            if self._pie:
                self._pie(self, total)
            super().showPage()
        super().save()


def canvas_numerado(pie):
    """El `canvasmaker` que hay que pasarle a `doc.build()` para que el pie salga.

    Vive aquí y no en `exports.py` porque existe solo para dibujar lo que arma
    `page_footer`: el día que el pie cambie, se cambian los dos a la vez.
    """

    def fabrica(*args, **kwargs):
        return _CanvasNumerado(*args, pie=pie, **kwargs)

    return fabrica
