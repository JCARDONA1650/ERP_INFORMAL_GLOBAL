"""Compras y proveedores desde la API: quién entra y qué se valida."""
import datetime as dt
from decimal import Decimal

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from finance.models import ProjectExpense
from projects.models import Project
from purchases.models import KIND_MATERIAL, PurchaseCategory, Supplier
from tenants.context import tenant_context
from tenants.testing import api, make_company

from .testing import TenantAPITestCase

COMPRAS = "purchases/"
PROVEEDORES = "suppliers/"


class ComprasApiTests(TenantAPITestCase):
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
