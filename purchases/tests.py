"""Compras: que el gasto y la compra no se separen nunca."""
import datetime as dt
from decimal import Decimal

from django.contrib.auth import get_user_model

from finance.models import ProjectExpense
from projects.models import Project
from tenants.context import tenant_context
from tenants.testing import TenantTestCase, make_company

from .models import (
    KIND_EQUIPMENT,
    KIND_MATERIAL,
    Purchase,
    PurchaseCategory,
    Supplier,
)
from .services import delete_purchase, save_purchase

HOY = dt.date(2026, 12, 5)


class Base(TenantTestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = get_user_model().objects.create_user("compras", password="x")
        cls.obra = Project.objects.create(name="Torre Chapinero")
        cls.proveedor = Supplier.objects.create(tax_id="900.123.456", name="Ferretería El Tornillo")
        cls.categoria = PurchaseCategory.objects.create(name="Pintura", kind=KIND_MATERIAL)

    def comprar(self, lineas=None, **extra) -> Purchase:
        datos = {
            "date": HOY, "supplier": self.proveedor, "category": self.categoria,
            "project": self.obra, "doc_number": "FE-100",
        }
        datos.update(extra)
        compra = Purchase(created_by=self.user, **datos)
        return save_purchase(
            compra,
            lineas if lineas is not None else [
                {"description": "Pintura blanca", "quantity": Decimal("10"),
                 "unit": "galón", "unit_price": Decimal("85000")},
            ],
            self.user,
        )


class ProveedorTests(Base):
    def test_el_documento_se_guarda_limpio(self):
        self.assertEqual(self.proveedor.tax_id, "900123456")

    def test_dos_empresas_pueden_tener_el_mismo_proveedor(self):
        """Son clientes distintos de la plataforma: no se ven entre sí."""
        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            vecino = Supplier.objects.create(tax_id="900123456", name="El Tornillo")
        self.assertNotEqual(vecino.company_id, self.proveedor.company_id)


class CompraTests(Base):
    def test_el_total_sale_de_las_lineas(self):
        compra = self.comprar()
        self.assertEqual(compra.subtotal, Decimal("850000"))
        self.assertEqual(compra.total, Decimal("850000"))

    def test_el_impuesto_se_suma_al_total(self):
        compra = self.comprar(tax=Decimal("161500"))
        self.assertEqual(compra.total, Decimal("1011500"))

    def test_la_moneda_es_la_de_la_empresa_y_no_se_elige(self):
        self.assertEqual(self.comprar().currency, "COP")

    def test_en_pesos_no_se_arrastran_centavos(self):
        compra = self.comprar(
            lineas=[{"description": "Cemento", "quantity": Decimal("3"),
                     "unit": "bulto", "unit_price": Decimal("28333.33")}]
        )
        self.assertEqual(compra.total, Decimal("85000"))

    def test_deja_un_gasto_en_finanzas_con_su_explicacion(self):
        compra = self.comprar()
        gasto = ProjectExpense.objects.get()
        self.assertEqual(compra.expense_id, gasto.pk)
        self.assertEqual(gasto.amount, compra.total)
        self.assertEqual(gasto.project_id, self.obra.pk)
        self.assertEqual(gasto.category, "materials")
        self.assertIn("Ferretería El Tornillo", gasto.description)
        self.assertIn("FE-100", gasto.description)

    def test_corregir_la_compra_corrige_su_gasto_sin_duplicarlo(self):
        compra = self.comprar()
        save_purchase(
            compra,
            [{"description": "Pintura blanca", "quantity": Decimal("12"),
              "unit": "galón", "unit_price": Decimal("85000")}],
            self.user,
        )
        self.assertEqual(ProjectExpense.objects.count(), 1)
        self.assertEqual(ProjectExpense.objects.get().amount, Decimal("1020000"))

    def test_borrar_la_compra_se_lleva_su_gasto(self):
        delete_purchase(self.comprar(), self.user)
        self.assertEqual(Purchase.objects.count(), 0)
        self.assertEqual(ProjectExpense.objects.count(), 0)

    def test_la_maquinaria_entra_con_su_propia_categoria_de_gasto(self):
        maquina = PurchaseCategory.objects.create(name="Maquinaria", kind=KIND_EQUIPMENT)
        self.comprar(category=maquina, doc_number="FE-200")
        self.assertEqual(ProjectExpense.objects.get().category, "tools")

    def test_una_compra_sin_numero_tambien_se_registra(self):
        """En obra se compra con recibo todos los días: no se bloquea."""
        compra = self.comprar(doc_number="", doc_type="informal")
        self.assertEqual(compra.doc_number, "")
        self.assertIn("Recibo", compra.expense.description)
