"""El membrete desde la API: quién lo cambia y qué se admite como imagen."""
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from accounts.models import AuditLog
from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from reports.models import Letterhead

from .testing import TenantAPITestCase

MEMBRETE = "letterhead/"


def imagen(ancho=400, alto=120, formato="PNG", nombre="logo.png") -> SimpleUploadedFile:
    buffer = BytesIO()
    Image.new("RGB", (ancho, alto), (40, 90, 160)).save(buffer, format=formato)
    return SimpleUploadedFile(nombre, buffer.getvalue(), content_type="image/png")


class MembreteApiTests(TenantAPITestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.hr = cls.make_user("hr", RRHH)
        cls.sup = cls.make_user("sup", SUPERVISOR)
        cls.company.tax_id = "900.123.456-7"
        cls.company.address = "Calle 100 #15-20, Bogotá"
        cls.company.save()

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    # ── quién entra ──

    def test_la_primera_vez_viene_vacío_y_ya_existe(self):
        """Así la pantalla no distingue entre «no hay» y «está sin llenar»."""
        r = self.client.get(self.url(MEMBRETE))
        self.assertEqual(r.status_code, 200, r.data)
        self.assertFalse(r.data["has_logo"])
        self.assertEqual(r.data["accent_color"], "#2F6FB0")
        self.assertEqual(Letterhead.all_objects.filter(company=self.company).count(), 1)

    def test_pedirlo_dos_veces_no_crea_dos(self):
        self.client.get(self.url(MEMBRETE))
        self.client.get(self.url(MEMBRETE))
        self.assertEqual(Letterhead.all_objects.filter(company=self.company).count(), 1)

    def test_rrhh_no_lo_configura(self):
        """Es la cara de la empresa: RRHH descarga documentos, no decide cómo se ven."""
        self.client.force_authenticate(self.hr)
        self.assertEqual(self.client.get(self.url(MEMBRETE)).status_code, 403)

    def test_el_supervisor_tampoco(self):
        self.client.force_authenticate(self.sup)
        self.assertEqual(self.client.get(self.url(MEMBRETE)).status_code, 403)

    # ── los datos ──

    def test_se_guardan_los_datos_y_queda_en_la_bitácora(self):
        r = self.client.patch(
            self.url(MEMBRETE),
            {"signature_name": "Ana María Torres", "signature_title": "Jefe de Nómina",
             "accent_color": "#8a1538"},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["accent_color"], "#8A1538")
        self.assertTrue(AuditLog.objects.filter(entity="Letterhead").exists())

    def test_la_cabecera_se_propone_con_los_datos_de_la_empresa(self):
        """No se teclea dos veces lo que la empresa ya tiene."""
        datos = self.client.get(self.url(MEMBRETE)).data
        self.assertIn("NIT 900.123.456-7", datos["header_preview"])
        self.assertIn("Calle 100 #15-20, Bogotá", datos["header_preview"])

    def test_un_color_que_no_es_color_no_entra(self):
        r = self.client.patch(
            self.url(MEMBRETE), {"accent_color": "rojo"}, format="json"
        )
        self.assertEqual(r.status_code, 400, r.data)

    def test_la_firma_se_sube_antes_de_saber_quién_firma(self):
        """Primero se escanea el papel y después se escribe el nombre."""
        r = self.client.post(
            self.url(MEMBRETE),
            {"field": "signature_image", "file": imagen(200, 80)},
            format="multipart",
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["has_signature"])
        self.assertEqual(r.data["signature_name"], "")

    # ── las imágenes ──

    def test_se_sube_el_logo(self):
        r = self.client.post(
            self.url(MEMBRETE), {"field": "logo", "file": imagen()}, format="multipart"
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["has_logo"])

    def test_se_quita_el_logo_sin_perder_lo_demás(self):
        self.client.patch(self.url(MEMBRETE), {"footer_text": "Interno"}, format="json")
        self.client.post(
            self.url(MEMBRETE), {"field": "logo", "file": imagen()}, format="multipart"
        )
        r = self.client.delete(self.url(f"{MEMBRETE}?field=logo"))
        self.assertEqual(r.status_code, 200, r.data)
        self.assertFalse(r.data["has_logo"])
        self.assertEqual(r.data["footer_text"], "Interno")

    def test_un_archivo_que_no_es_imagen_no_pasa(self):
        """La extensión no prueba nada: el archivo se abre de verdad."""
        falso = SimpleUploadedFile("logo.png", b"no soy una imagen", content_type="image/png")
        r = self.client.post(
            self.url(MEMBRETE), {"field": "logo", "file": falso}, format="multipart"
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("imagen", str(r.data["file"]).lower())

    def test_una_imagen_enorme_no_pasa(self):
        """Un logo gigante en cada página hace un PDF que no se puede mandar."""
        r = self.client.post(
            self.url(MEMBRETE), {"field": "logo", "file": imagen(4000, 300)},
            format="multipart",
        )
        self.assertEqual(r.status_code, 400, r.data)

    def test_hay_que_decir_qué_imagen_se_sube(self):
        r = self.client.post(
            self.url(MEMBRETE), {"field": "cualquiera", "file": imagen()}, format="multipart"
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("field", r.data)

    def test_sin_archivo_lo_dice(self):
        r = self.client.post(self.url(MEMBRETE), {"field": "logo"}, format="multipart")
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("file", r.data)


class MuestraTests(TenantAPITestCase):
    """La vista previa: el PDF de verdad, con gente que no existe."""

    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.hr = cls.make_user("hr", RRHH)

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def test_devuelve_un_pdf_para_ver_dentro_de_la_pantalla(self):
        r = self.client.get(self.url(f"{MEMBRETE}preview/"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertIn("inline", r["Content-Disposition"])
        self.assertTrue(r.content.startswith(b"%PDF"))

    def test_no_hace_falta_tener_nóminas_hechas(self):
        """La muestra no busca nada en la base: se inventa entera."""
        from payroll.models import PayrollPeriod

        self.assertEqual(PayrollPeriod.objects.count(), 0)
        self.assertEqual(self.client.get(self.url(f"{MEMBRETE}preview/")).status_code, 200)

    def test_rrhh_no_la_ve(self):
        self.client.force_authenticate(self.hr)
        self.assertEqual(self.client.get(self.url(f"{MEMBRETE}preview/")).status_code, 403)
