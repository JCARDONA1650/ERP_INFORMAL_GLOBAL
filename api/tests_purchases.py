"""Compras y proveedores desde la API: quién entra y qué se valida."""
import datetime as dt
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from finance.models import ProjectExpense
from projects.models import Project
from purchases.models import KIND_MATERIAL, PurchaseCategory, Supplier
from tenants.context import tenant_context
from tenants.testing import api, make_company

from .testing import TenantAPITestCase

COMPRAS = "purchases/"
PROVEEDORES = "suppliers/"


class ComprasBase(TenantAPITestCase):
    """La obra, el proveedor y la categoría que usan todas las pruebas."""

    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.hr = cls.make_user("hr", RRHH)
        cls.sup = cls.make_user("sup", SUPERVISOR)
        cls.obra = Project.objects.create(name="Torre Chapinero")
        cls.proveedor = Supplier.objects.create(tax_id="900123456", name="El Tornillo")
        cls.categoria = PurchaseCategory.objects.create(name="Pintura", kind=KIND_MATERIAL)

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def cuerpo(self, **extra) -> dict:
        datos = {
            "date": "2026-12-05",
            "supplier": self.proveedor.pk,
            "category": self.categoria.pk,
            "project": self.obra.pk,
            "doc_type": "formal",
            "doc_number": "FE-100",
            "tax": "161500",
            "lines": [
                {"description": "Pintura blanca", "quantity": "10", "unit": "galón",
                 "unit_price": "85000"}
            ],
        }
        datos.update(extra)
        return datos

    def crear(self, **extra):
        return self.client.post(self.url(COMPRAS), self.cuerpo(**extra), format="json")


class ComprasApiTests(ComprasBase):
    # ── alta y cálculo ──

    def test_el_administrador_registra_una_compra(self):
        r = self.crear()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["subtotal"], "850000.00")
        self.assertEqual(r.data["total"], "1011500.00")
        self.assertEqual(r.data["currency"], "COP")
        self.assertEqual(r.data["lines"][0]["amount"], "850000.00")

    def test_la_compra_aparece_como_gasto_en_finanzas(self):
        self.crear()
        gasto = self.client.get(self.url("finance/expenses/")).data["results"][0]
        self.assertEqual(gasto["amount"], "1011500.00")
        self.assertIn("El Tornillo", gasto["description"])

    def test_una_compra_sin_lineas_no_pasa(self):
        r = self.crear(lines=[])
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("lines", r.data)

    def test_la_misma_factura_del_mismo_proveedor_no_entra_dos_veces(self):
        self.assertEqual(self.crear().status_code, 201)
        repetida = self.crear()
        self.assertEqual(repetida.status_code, 400, repetida.data)
        self.assertIn("doc_number", repetida.data)

    def test_corregirla_no_duplica_el_gasto(self):
        compra = self.crear().data
        r = self.client.patch(
            self.url(f"{COMPRAS}{compra['id']}/"),
            {"lines": [{"description": "Pintura blanca", "quantity": "12",
                        "unit": "galón", "unit_price": "85000"}]},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(ProjectExpense.objects.count(), 1)
        self.assertEqual(r.data["subtotal"], "1020000.00")

    def test_borrarla_se_lleva_su_gasto(self):
        compra = self.crear().data
        self.assertEqual(
            self.client.delete(self.url(f"{COMPRAS}{compra['id']}/")).status_code, 204
        )
        self.assertEqual(ProjectExpense.objects.count(), 0)

    def test_se_filtran_por_obra_y_por_fecha(self):
        self.crear()
        self.assertEqual(
            self.client.get(f"{self.url(COMPRAS)}?project={self.obra.pk}").data["count"], 1
        )
        self.assertEqual(
            self.client.get(f"{self.url(COMPRAS)}?from=2027-01-01").data["count"], 0
        )

    # ── permisos ──

    def test_el_supervisor_no_ve_las_compras(self):
        self.client.force_authenticate(self.sup)
        self.assertEqual(self.client.get(self.url(COMPRAS)).status_code, 403)
        self.assertEqual(self.crear().status_code, 403)

    def test_recursos_humanos_tampoco(self):
        self.client.force_authenticate(self.hr)
        self.assertEqual(self.client.get(self.url(COMPRAS)).status_code, 403)

    # ── aislamiento ──

    def test_no_se_compra_a_un_proveedor_de_otra_empresa(self):
        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            ajeno = Supplier.objects.create(tax_id="800999", name="Ajeno")
        r = self.crear(supplier=ajeno.pk)
        self.assertEqual(r.status_code, 400, r.data)

    def test_las_compras_de_otra_empresa_no_se_ven(self):
        self.crear()
        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            vecino = self.make_user("adm-otra", ADMINISTRADOR, company=otra)
        self.client.force_authenticate(vecino)
        self.assertEqual(self.client.get(api(COMPRAS, "otra")).data["count"], 0)


class ProveedoresApiTests(TenantAPITestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def test_se_crea_y_el_documento_queda_limpio(self):
        r = self.client.post(
            self.url(PROVEEDORES),
            {"tax_id": "900.123.456-7", "name": "  El   Tornillo  "},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["tax_id"], "900123456-7")
        self.assertEqual(r.data["name"], "El Tornillo")

    def test_no_se_repite_el_documento_dentro_de_la_empresa(self):
        Supplier.objects.create(tax_id="900123456", name="El Tornillo")
        r = self.client.post(
            self.url(PROVEEDORES), {"tax_id": "900123456", "name": "Otro"}, format="json"
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("tax_id", r.data)

    def test_no_se_borran_se_desactivan(self):
        proveedor = Supplier.objects.create(tax_id="900123456", name="El Tornillo")
        self.assertEqual(
            self.client.delete(self.url(f"{PROVEEDORES}{proveedor.pk}/")).status_code, 405
        )
        r = self.client.patch(
            self.url(f"{PROVEEDORES}{proveedor.pk}/"), {"active": False}, format="json"
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertFalse(r.data["active"])


class SoporteTests(ComprasBase):
    """El papel de la compra. Se sube después, que es el orden en que ocurre."""

    def test_se_adjunta_el_soporte_despues_de_registrar_la_compra(self):
        compra = self.crear().data
        self.assertFalse(compra["has_attachment"])

        archivo = SimpleUploadedFile("factura.pdf", b"%PDF-1.4 ", content_type="application/pdf")
        r = self.client.post(
            self.url(f"{COMPRAS}{compra['id']}/attachment/"),
            {"attachment": archivo},
            format="multipart",
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["has_attachment"])

    def test_el_soporte_se_puede_volver_a_abrir(self):
        compra = self.crear().data
        self.client.post(
            self.url(f"{COMPRAS}{compra['id']}/attachment/"),
            {"attachment": SimpleUploadedFile("recibo.png", b"\x89PNG", content_type="image/png")},
            format="multipart",
        )
        r = self.client.get(self.url(f"{COMPRAS}{compra['id']}/attachment/"))
        self.assertEqual(r.status_code, 200)

    def test_una_compra_sin_soporte_no_tiene_qué_abrir(self):
        compra = self.crear().data
        r = self.client.get(self.url(f"{COMPRAS}{compra['id']}/attachment/"))
        self.assertEqual(r.status_code, 404)

    def test_sin_archivo_lo_dice(self):
        compra = self.crear().data
        r = self.client.post(
            self.url(f"{COMPRAS}{compra['id']}/attachment/"), {}, format="multipart"
        )
        self.assertEqual(r.status_code, 400, r.data)

    def test_el_supervisor_no_adjunta_nada(self):
        compra = self.crear().data
        self.client.force_authenticate(self.sup)
        r = self.client.post(
            self.url(f"{COMPRAS}{compra['id']}/attachment/"),
            {"attachment": SimpleUploadedFile("x.pdf", b"%PDF", content_type="application/pdf")},
            format="multipart",
        )
        self.assertEqual(r.status_code, 403)


class DocumentoDelProveedorTests(ComprasBase):
    """«901555777-1» y «901555777» son el mismo NIT."""

    def crear_proveedor(self, tax_id, nombre):
        return self.client.post(
            self.url(PROVEEDORES), {"tax_id": tax_id, "name": nombre}, format="json"
        )

    def test_el_mismo_nit_con_y_sin_digito_de_verificacion_es_el_mismo(self):
        self.assertEqual(self.crear_proveedor("901555777-1", "Aceros del Sur").status_code, 201)
        r = self.crear_proveedor("901555777", "Aceros del Sur S.A.S.")
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("Aceros del Sur", str(r.data["tax_id"]))

    def test_y_al_revés_también(self):
        self.assertEqual(self.crear_proveedor("901555778", "Cementos Caribe").status_code, 201)
        self.assertEqual(self.crear_proveedor("901555778-3", "Cementos Caribe").status_code, 400)

    def test_el_documento_se_guarda_como_lo_escribieron(self):
        """El dígito de verificación va en la factura: no se tira."""
        r = self.crear_proveedor("901.555.779-2", "Maderas del Norte")
        self.assertEqual(r.data["tax_id"], "901555779-2")

    def test_dos_nit_distintos_siguen_siendo_dos(self):
        self.assertEqual(self.crear_proveedor("901555780", "Uno").status_code, 201)
        self.assertEqual(self.crear_proveedor("901555781", "Dos").status_code, 201)


class DocumentoEstadounidenseTests(TenantAPITestCase):
    """Un EIN lleva guion y no es un dígito de verificación."""

    company_slug = "ambu"
    company_country = "US"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def test_dos_ein_parecidos_no_se_confunden(self):
        primero = self.client.post(
            self.url(PROVEEDORES), {"tax_id": "59-1234567", "name": "Gulf Supply"}, format="json"
        )
        self.assertEqual(primero.status_code, 201, primero.data)
        segundo = self.client.post(
            self.url(PROVEEDORES), {"tax_id": "59-1234568", "name": "Miami Depot"}, format="json"
        )
        self.assertEqual(segundo.status_code, 201, segundo.data)

    def test_el_mismo_ein_con_y_sin_guion_es_el_mismo(self):
        """En Estados Unidos el guion es cómo se escribe, no un dato aparte."""
        self.client.post(
            self.url(PROVEEDORES), {"tax_id": "59-1234567", "name": "Gulf Supply"}, format="json"
        )
        r = self.client.post(
            self.url(PROVEEDORES), {"tax_id": "591234567", "name": "Gulf Supply Inc"}, format="json"
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("Gulf Supply", str(r.data["tax_id"]))
