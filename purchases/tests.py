"""Compras y equipos: que el gasto y lo que lo causó no se separen nunca."""
import datetime as dt
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError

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
from .asset_schema import clean_country_data, fields_for
from .assets import (
    ACQ_CREDIT,
    ACQ_RENTAL,
    EVENT_HOURMETER,
    EVENT_INSTALMENT,
    EVENT_MAINTENANCE,
    EVENT_RETIREMENT,
    EVENT_SOAT,
    STATUS_RETIRED,
    Asset,
    AssetEvent,
    proximos_vencimientos,
)
from .services import (
    PurchaseError,
    asset_from_purchase,
    delete_purchase,
    register_event,
    save_purchase,
)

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


# ───────────────── equipos ─────────────────


class EsquemaDelPaisTests(TenantTestCase):
    """Lo que pide cada país es una lista, no columnas de la tabla."""

    company_slug = "andinas"
    company_country = "CO"

    def test_cada_pais_pide_lo_suyo(self):
        claves_co = {c.key for c in fields_for("CO")}
        claves_us = {c.key for c in fields_for("US")}
        self.assertIn("runt_codigo", claves_co)
        self.assertIn("dr405_county", claves_us)
        self.assertEqual(claves_co & claves_us, set())

    def test_un_pais_sin_esquema_no_revienta(self):
        self.assertEqual(fields_for("MX"), [])

    def test_solo_se_guardan_las_claves_del_pais(self):
        valores, errores = clean_country_data("CO", {"placa": "SKT123", "dr405_county": "Miami"})
        self.assertEqual(valores, {"placa": "SKT123"})
        self.assertIn("dr405_county", errores)

    def test_un_numero_mal_tecleado_se_dice_no_se_guarda(self):
        valores, errores = clean_country_data("CO", {"depreciacion_anual_pct": "diez"})
        self.assertEqual(valores, {})
        self.assertIn("depreciacion_anual_pct", errores)

    def test_la_coma_decimal_se_entiende(self):
        """En Colombia se escribe 7,5 y no 7.5."""
        valores, _ = clean_country_data("CO", {"depreciacion_anual_pct": "7,5"})
        self.assertEqual(valores["depreciacion_anual_pct"], "7.5")

    def test_lo_vacio_no_se_guarda(self):
        valores, errores = clean_country_data("CO", {"placa": "   ", "soat_numero": None})
        self.assertEqual((valores, errores), ({}, {}))


class EquipoBase(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.maquina = Asset.objects.create(
            name="Retroexcavadora", brand="Caterpillar", model="420F",
            serial="cat420f-0099", project=cls.obra, cost=Decimal("320000000"),
            bought_on=HOY, created_by=cls.user,
        )


class FichaDelEquipoTests(EquipoBase):
    def test_el_serial_se_guarda_en_mayusculas(self):
        self.assertEqual(self.maquina.serial, "CAT420F-0099")

    def test_no_entra_en_servicio_antes_de_comprarse(self):
        self.maquina.in_service_on = HOY - dt.timedelta(days=1)
        with self.assertRaises(DjangoValidationError):
            self.maquina.save()

    def test_la_alquilada_no_se_deprecia(self):
        with self.assertRaises(DjangoValidationError):
            Asset.objects.create(
                name="Torre grúa", acquisition=ACQ_RENTAL, useful_life_months=120,
                project=self.obra, created_by=self.user,
            )

    def test_la_alquilada_no_es_de_la_empresa(self):
        alquilada = Asset.objects.create(
            name="Compresor", acquisition=ACQ_RENTAL, project=self.obra, created_by=self.user
        )
        self.assertFalse(alquilada.is_owned)
        self.assertTrue(self.maquina.is_owned)

    def test_nace_de_la_compra_sin_teclear_dos_veces_lo_mismo(self):
        categoria = PurchaseCategory.objects.create(name="Maquinaria", kind=KIND_EQUIPMENT)
        compra = self.comprar(
            category=categoria, doc_number="FE-900",
            lineas=[{"description": "Minicargador", "quantity": Decimal("1"),
                     "unit": "unidad", "unit_price": Decimal("95000000")}],
        )
        equipo = asset_from_purchase(compra, self.user, name="Minicargador")
        self.assertEqual(equipo.supplier_id, compra.supplier_id)
        self.assertEqual(equipo.project_id, compra.project_id)
        self.assertEqual(equipo.cost, Decimal("95000000"))
        self.assertEqual(equipo.bought_on, compra.date)


class EventosDelEquipoTests(EquipoBase):
    def _evento(self, **datos):
        datos.setdefault("date", HOY)
        return register_event(AssetEvent(asset=self.maquina, **datos), self.user)

    def test_lo_que_cuesta_deja_su_gasto_el_dia_que_se_paga(self):
        """Una máquina a crédito no entra de golpe: entra cuota a cuota."""
        self.maquina.acquisition = ACQ_CREDIT
        self.maquina.save()
        pago = HOY + dt.timedelta(days=40)
        evento = self._evento(type=EVENT_INSTALMENT, date=pago, cost=Decimal("8500000"))

        gasto = ProjectExpense.objects.get()
        self.assertEqual(evento.expense_id, gasto.pk)
        self.assertEqual(gasto.amount, Decimal("8500000"))
        self.assertEqual(gasto.date, pago)
        self.assertEqual(gasto.project_id, self.obra.pk)
        self.assertEqual(gasto.category, "tools")
        self.assertIn("Retroexcavadora", gasto.description)

    def test_lo_que_no_cuesta_no_deja_gasto(self):
        """Apuntar el horómetro no es pagar nada."""
        self._evento(type=EVENT_HOURMETER, hourmeter=1200)
        self.assertEqual(ProjectExpense.objects.count(), 0)

    def test_la_lectura_sube_el_horometro_de_la_ficha(self):
        self._evento(type=EVENT_HOURMETER, hourmeter=1200)
        self.maquina.refresh_from_db()
        self.assertEqual(self.maquina.hourmeter, 1200)

    def test_el_horometro_no_camina_hacia_atras(self):
        """Un horómetro no baja: si llega una lectura menor, es un error de tecleo."""
        self._evento(type=EVENT_HOURMETER, hourmeter=1200)
        self._evento(type=EVENT_HOURMETER, hourmeter=900, date=HOY + dt.timedelta(days=1))
        self.maquina.refresh_from_db()
        self.assertEqual(self.maquina.hourmeter, 1200)

    def test_la_baja_deja_la_maquina_dada_de_baja(self):
        self._evento(type=EVENT_RETIREMENT, notes="Vendida")
        self.maquina.refresh_from_db()
        self.assertEqual(self.maquina.status, STATUS_RETIRED)

    def test_un_costo_sin_obra_no_se_sabe_a_quien_cargarlo(self):
        self.maquina.project = None
        self.maquina.save()
        with self.assertRaises(PurchaseError):
            self._evento(type=EVENT_MAINTENANCE, cost=Decimal("450000"))
        self.assertEqual(ProjectExpense.objects.count(), 0)

    def test_no_vence_antes_de_empezar(self):
        with self.assertRaises(DjangoValidationError):
            self._evento(type=EVENT_SOAT, due_on=HOY - dt.timedelta(days=1))

    def test_corregir_el_evento_corrige_su_gasto_sin_duplicarlo(self):
        evento = self._evento(type=EVENT_MAINTENANCE, cost=Decimal("450000"))
        evento.cost = Decimal("520000")
        register_event(evento, self.user)
        self.assertEqual(ProjectExpense.objects.count(), 1)
        self.assertEqual(ProjectExpense.objects.get().amount, Decimal("520000"))


class VencimientosTests(EquipoBase):
    def _vence(self, maquina, tipo, dias, desde=None):
        return register_event(
            AssetEvent(
                asset=maquina, type=tipo, date=desde or HOY,
                due_on=(desde or HOY) + dt.timedelta(days=dias),
            ),
            self.user,
        )

    def test_avisa_de_lo_que_vence_pronto_y_de_lo_que_ya_vencio(self):
        self._vence(self.maquina, EVENT_SOAT, 10)
        proximos = proximos_vencimientos(dias=30)
        self.assertEqual([e.type for e in proximos], [EVENT_SOAT])

    def test_lo_que_vence_lejos_todavia_no_es_noticia(self):
        self._vence(self.maquina, EVENT_SOAT, 200)
        self.assertEqual(proximos_vencimientos(dias=30), [])

    def test_renovar_una_poliza_calla_la_anterior(self):
        """Avisar del SOAT viejo después de renovarlo sería ruido."""
        viejo = HOY - dt.timedelta(days=360)
        self._vence(self.maquina, EVENT_SOAT, 365, desde=viejo)   # venció hace 5 días
        nuevo = self._vence(self.maquina, EVENT_SOAT, 10)
        proximos = proximos_vencimientos(dias=30)
        self.assertEqual([e.pk for e in proximos], [nuevo.pk])

    def test_de_una_maquina_dada_de_baja_no_se_avisa(self):
        self._vence(self.maquina, EVENT_SOAT, 10)
        self.maquina.status = STATUS_RETIRED
        self.maquina.save()
        self.assertEqual(proximos_vencimientos(dias=30), [])

    def test_una_empresa_no_ve_los_vencimientos_de_la_otra(self):
        """El evento no lleva empresa: la lleva su máquina. Si no se filtra por
        ella, el aviso del SOAT del vecino aparece en nuestra pantalla."""
        self._vence(self.maquina, EVENT_SOAT, 10)
        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            self.assertEqual(proximos_vencimientos(dias=30), [])
