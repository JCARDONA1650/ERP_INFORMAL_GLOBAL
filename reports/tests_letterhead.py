"""El membrete: que salga, que no se repita y que nunca impida la descarga."""
import datetime as dt
import re
from decimal import Decimal
from io import BytesIO

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from reportlab import rl_config

from payroll.models import REGIME_INFORMAL, PayrollPeriod
from projects.models import Project
from tenants.context import tenant_context
from tenants.testing import TenantTestCase, make_company
from workers.models import PAY_HOURLY, Employee

from .exports import payroll_table, to_pdf
from .models import Letterhead, for_company

QUINCENA = (dt.date(2026, 12, 1), dt.date(2026, 12, 15))


def png(ancho=400, alto=120, color=(40, 90, 160)) -> SimpleUploadedFile:
    buffer = BytesIO()
    Image.new("RGB", (ancho, alto), color).save(buffer, format="PNG")
    return SimpleUploadedFile("logo.png", buffer.getvalue(), content_type="image/png")


def texto_del_pdf(pdf: bytes) -> list[str]:
    """Lo que de verdad quedó escrito en el documento.

    Se apaga la compresión para poder leerlo: comprobar que el membrete «está»
    mirando solo el tamaño del archivo no comprueba nada.
    """
    crudo = pdf.decode("latin-1")
    return [
        # En un PDF los paréntesis del texto van escapados, porque son los
        # delimitadores de la cadena. «Salud \(trabajador\)» no es lo que lee
        # nadie: se devuelven como se imprimieron.
        pieza.encode("latin-1").decode("unicode_escape", "replace")
        .replace(r"\(", "(").replace(r"\)", ")")
        for pieza in re.findall(r"\((.*?)\)\s*Tj", crudo)
    ]


class Base(TenantTestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.company.tax_id = "900.123.456-7"
        cls.company.address = "Calle 100 #15-20, Bogotá"
        cls.company.contact_email = "nomina@andinas.test"
        cls.company.save()

        cls.user = cls.make_user("adm")
        cls.obra = Project.objects.create(name="Torre Chapinero")
        empleado = Employee.objects.create(
            full_name="Ana Gomez", pay_type=PAY_HOURLY, hourly_rate=Decimal("10000")
        )
        cls.obra.employees.add(empleado)
        cls.periodo = PayrollPeriod.objects.create(
            start_date=QUINCENA[0], end_date=QUINCENA[1],
            regime=REGIME_INFORMAL, created_by=cls.user,
        )

    def setUp(self):
        super().setUp()
        # Sin comprimir, para poder leer el texto en las pruebas.
        self.addCleanup(setattr, rl_config, "pageCompression", rl_config.pageCompression)
        rl_config.pageCompression = 0

    def pdf(self) -> list[str]:
        return texto_del_pdf(to_pdf(payroll_table(self.periodo)))


class SinPlantillaTests(Base):
    def test_sin_plantilla_el_documento_sale_igual(self):
        """Nadie se queda sin poder descargar por no haber subido un logo."""
        piezas = self.pdf()
        self.assertIn("Nómina", piezas)
        self.assertNotIn("Construcciones Andinas", " ".join(piezas))

    def test_aun_así_va_numerado(self):
        """La numeración no depende del membrete: la necesita cualquier impresión."""
        self.assertTrue(any(" 1 de 1" in p for p in self.pdf()))


class CabeceraTests(Base):
    def setUp(self):
        super().setUp()
        self.plantilla = Letterhead.objects.create(accent_color="#8a1538")

    def test_la_cabecera_lleva_el_nombre_y_los_datos_de_la_empresa(self):
        piezas = self.pdf()
        self.assertIn(self.company.name, piezas)
        self.assertIn("NIT 900.123.456-7", piezas)
        self.assertIn("Calle 100 #15-20, Bogotá", piezas)

    def test_las_líneas_se_pueden_escribir_a_mano(self):
        self.plantilla.header_lines = "Régimen común\nGran contribuyente"
        self.plantilla.save()
        piezas = self.pdf()
        self.assertIn("Régimen común", piezas)
        self.assertIn("Gran contribuyente", piezas)
        self.assertNotIn("NIT 900.123.456-7", piezas)

    def test_el_color_se_guarda_en_mayúsculas(self):
        self.assertEqual(self.plantilla.accent_color, "#8A1538")

    def test_un_color_que_no_es_color_no_entra(self):
        self.plantilla.accent_color = "rojo"
        with self.assertRaises(DjangoValidationError):
            self.plantilla.save()

    def test_el_pie_dice_de_dónde_salió_y_cuántas_páginas_son(self):
        self.plantilla.footer_text = "Documento interno"
        self.plantilla.save()
        piezas = self.pdf()
        self.assertIn("Documento interno", piezas)
        self.assertTrue(any(" 1 de 1" in p for p in piezas))


class LogoTests(Base):
    def test_un_logo_ilegible_no_impide_la_descarga(self):
        """Un reporte sin logo es peor que ninguno, pero mucho mejor que nada."""
        plantilla = Letterhead.objects.create()
        plantilla.logo.save("roto.png", SimpleUploadedFile("roto.png", b"no soy una imagen"))
        pdf = to_pdf(payroll_table(self.periodo))
        self.assertIn(self.company.name, texto_del_pdf(pdf))
        self.assertNotIn(b"/XObject", pdf)

    def test_el_logo_de_verdad_se_dibuja(self):
        """Comprobar solo que el documento «sale» no comprueba nada: salía
        igual con el logo roto, y así estuvo saliendo sin logo ninguno."""
        plantilla = Letterhead.objects.create()
        plantilla.logo.save("logo.png", png())
        pdf = to_pdf(payroll_table(self.periodo))
        self.assertIn(b"/XObject", pdf)
        self.assertIn(self.company.name, texto_del_pdf(pdf))


class FirmaTests(Base):
    def setUp(self):
        super().setUp()
        self.plantilla = Letterhead.objects.create(
            signature_name="Ana María Torres", signature_title="Jefe de Nómina"
        )

    def test_la_nómina_se_firma(self):
        piezas = self.pdf()
        self.assertIn("Ana María Torres", piezas)
        self.assertIn("Jefe de Nómina", piezas)

    def test_sin_imagen_queda_la_raya_para_firmar_a_mano(self):
        """En obra lo normal es imprimir y firmar: hace falta el renglón."""
        self.assertFalse(self.plantilla.signature_image)
        self.assertTrue(any(set(p) == {"_"} for p in self.pdf()))

    def test_se_puede_apagar_sin_borrarla(self):
        self.plantilla.show_signature_in_payroll = False
        self.plantilla.save()
        self.assertNotIn("Ana María Torres", self.pdf())
        self.plantilla.refresh_from_db()
        self.assertEqual(self.plantilla.signature_name, "Ana María Torres")

    def test_los_demás_reportes_no_se_firman(self):
        """Una firma en un informe de costos sobra."""
        from .exports import attendance_table

        tabla = attendance_table([], QUINCENA[0], QUINCENA[1])
        self.assertFalse(tabla.signed)
        piezas = texto_del_pdf(to_pdf(tabla))
        self.assertIn(self.company.name, piezas)  # cabecera sí
        self.assertNotIn("Ana María Torres", piezas)  # firma no

    def test_la_firma_escaneada_se_dibuja(self):
        self.plantilla.signature_image = png(300, 100)
        self.plantilla.save()
        self.assertIn(b"/XObject", to_pdf(payroll_table(self.periodo)))

    def test_la_imagen_se_puede_subir_antes_que_el_nombre(self):
        """Exigir el nombre primero convierte el formulario en una trampa."""
        self.plantilla.signature_name = ""
        self.plantilla.signature_image = png(200, 80)
        self.plantilla.save()
        self.assertTrue(self.plantilla.firma_lista)
        self.assertNotIn("Ana María Torres", self.pdf())


class UnaPorEmpresaTests(Base):
    def test_cada_empresa_tiene_la_suya(self):
        Letterhead.objects.create(footer_text="Andinas")
        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            Letterhead.objects.create(footer_text="Otra")
            self.assertEqual(for_company(otra).footer_text, "Otra")
        self.assertEqual(for_company(self.company).footer_text, "Andinas")

    def test_una_empresa_no_ve_el_membrete_de_la_otra(self):
        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            Letterhead.objects.create(footer_text="Otra")
        self.assertIsNone(for_company(self.company))


class MuestraTests(Base):
    """La muestra enseña el membrete, no los sueldos de nadie."""

    def test_los_datos_son_inventados_y_lo_dice(self):
        from .sample import sample_payroll_table

        piezas = texto_del_pdf(to_pdf(sample_payroll_table()))
        self.assertTrue(any("MUESTRA" in p for p in piezas))
        self.assertTrue(any("inventad" in p for p in piezas))

    def test_no_sale_nadie_de_la_empresa(self):
        from .sample import sample_payroll_table

        piezas = texto_del_pdf(to_pdf(sample_payroll_table()))
        self.assertNotIn("Ana Gomez", piezas)  # la trabajadora de verdad

    def test_en_pesos_sale_gente_con_cédula(self):
        from .sample import sample_payroll_table

        piezas = texto_del_pdf(to_pdf(sample_payroll_table()))
        self.assertTrue(any(p.startswith("CC ") for p in piezas))

    def test_lleva_la_firma_porque_es_lo_que_se_quiere_ver(self):
        Letterhead.objects.create(signature_name="Ana María Torres")
        from .sample import sample_payroll_table

        self.assertIn("Ana María Torres", texto_del_pdf(to_pdf(sample_payroll_table())))
