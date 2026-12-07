"""Dotación y tablero de compras desde la API."""
import datetime as dt
from decimal import Decimal

from django.utils import timezone

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from projects.models import Project
from purchases.assets import EVENT_SOAT, Asset, AssetEvent
from purchases.models import KIND_EQUIPMENT, KIND_MATERIAL, Purchase, PurchaseCategory, Supplier
from purchases.ppe import PpeDelivery
from purchases.services import register_event, save_purchase
from workers.models import Employee

from .testing import TenantAPITestCase

DOTACION = "ppe-deliveries/"
TABLERO = "purchases/overview/"
def hoy() -> dt.date:
    """El día de la empresa, preguntado cuando hace falta.

    Como constante de módulo se calcularía al importar, cuando todavía no hay
    zona horaria activada: a la una de la mañana en UTC, en Bogotá es ayer.
    """
    return timezone.localdate()


class DotacionApiTests(TenantAPITestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.hr = cls.make_user("hr", RRHH)
        cls.sup = cls.make_user("sup", SUPERVISOR)
        cls.ajeno = cls.make_user("sup2", SUPERVISOR)

        cls.obra = Project.objects.create(name="Torre Chapinero")
        cls.obra.supervisors.add(cls.sup)
        cls.otra = Project.objects.create(name="Vía Soacha")
        cls.otra.supervisors.add(cls.ajeno)

        cls.juan = Employee.objects.create(full_name="Juan Pérez", document_id="CO-100")
        cls.obra.employees.add(cls.juan)
        cls.ana = Employee.objects.create(full_name="Ana Gómez", document_id="CO-200")
        cls.otra.employees.add(cls.ana)

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def cuerpo(self, **extra) -> dict:
        datos = {
            "employee": self.juan.pk, "item": "Botas con puntera", "size": "42",
            "quantity": "1", "delivered_on": hoy().isoformat(),
        }
        datos.update(extra)
        return datos

    def entregar(self, **extra):
        return self.client.post(self.url(DOTACION), self.cuerpo(**extra), format="json")

    # ── quién entrega ──

    def test_el_administrador_entrega(self):
        r = self.entregar()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["employee_name"], "Juan Pérez")
        self.assertEqual(r.data["project_name"], "Torre Chapinero")

    def test_rrhh_tambien_entrega(self):
        self.client.force_authenticate(self.hr)
        self.assertEqual(self.entregar().status_code, 201)

    def test_el_supervisor_entrega_en_su_obra(self):
        self.client.force_authenticate(self.sup)
        self.assertEqual(self.entregar().status_code, 201)

    def test_el_supervisor_no_entrega_en_la_obra_de_otro(self):
        self.client.force_authenticate(self.sup)
        r = self.entregar(employee=self.ana.pk)
        self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(PpeDelivery.objects.count(), 0)

    def test_el_supervisor_solo_ve_lo_de_su_obra(self):
        self.entregar()
        self.entregar(employee=self.ana.pk, item="Casco")
        self.client.force_authenticate(self.sup)
        r = self.client.get(self.url(DOTACION))
        self.assertEqual([e["employee_name"] for e in r.data["results"]], ["Juan Pérez"])

    # ── lo que se valida ──

    def test_hay_que_decir_que_se_entrego(self):
        r = self.entregar(item="   ")
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("item", r.data)

    def test_no_se_entrega_algo_manana(self):
        r = self.entregar(delivered_on="2027-01-01")
        self.assertEqual(r.status_code, 400, r.data)

    # ── a quién le toca ──

    def test_quien_nunca_ha_recibido_nada_aparece(self):
        r = self.client.get(self.url(f"{DOTACION}pending/"))
        self.assertEqual(r.status_code, 200)
        nombres = [f["employee_name"] for f in r.data["workers"]]
        self.assertEqual(nombres, ["Ana Gómez", "Juan Pérez"])
        self.assertIsNone(r.data["workers"][0]["last_delivery"])

    def test_el_que_acaba_de_recibir_sale_de_la_lista(self):
        self.entregar()
        r = self.client.get(self.url(f"{DOTACION}pending/"))
        self.assertEqual([f["employee_name"] for f in r.data["workers"]], ["Ana Gómez"])

    def test_el_supervisor_solo_ve_a_los_suyos(self):
        self.client.force_authenticate(self.sup)
        r = self.client.get(self.url(f"{DOTACION}pending/"))
        self.assertEqual([f["employee_name"] for f in r.data["workers"]], ["Juan Pérez"])


class TableroApiTests(TenantAPITestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.sup = cls.make_user("sup", SUPERVISOR)
        cls.obra = Project.objects.create(
            name="Torre Chapinero", contract_value=Decimal("100000000")
        )
        proveedor = Supplier.objects.create(tax_id="900123456", name="El Tornillo")
        material = PurchaseCategory.objects.create(name="Pintura", kind=KIND_MATERIAL)
        maquinaria = PurchaseCategory.objects.create(name="Maquinaria", kind=KIND_EQUIPMENT)

        for fecha, categoria, soporte, numero, precio in (
            (dt.date(2026, 11, 10), material, "formal", "FE-500", "900000"),
            (dt.date(2026, 12, 2), maquinaria, "informal", "", "7000000"),
        ):
            compra = Purchase(
                created_by=cls.adm, date=fecha, supplier=proveedor, category=categoria,
                project=cls.obra, doc_type=soporte, doc_number=numero,
            )
            save_purchase(
                compra,
                [{"description": "Lo comprado", "quantity": Decimal("1"),
                  "unit": "unidad", "unit_price": Decimal(precio)}],
                cls.adm,
            )

        cls.maquina = Asset.objects.create(
            name="Retroexcavadora", serial="CAT-1", project=cls.obra,
            cost=Decimal("320000000"), created_by=cls.adm,
        )

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def test_el_supervisor_no_entra_al_tablero(self):
        """Todo lo que hay aquí son importes."""
        self.client.force_authenticate(self.sup)
        self.assertEqual(self.client.get(self.url(TABLERO)).status_code, 403)

    def test_las_cinco_preguntas_vienen_en_una_sola_peticion(self):
        r = self.client.get(self.url(TABLERO))
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["currency"], "COP")
        for clave in ("by_month", "by_project", "top_suppliers", "documents", "assets"):
            self.assertIn(clave, r.data)

    def test_el_gasto_por_mes_abre_por_clase(self):
        meses = {m["month"]: m for m in self.client.get(self.url(TABLERO)).data["by_month"]["months"]}
        self.assertEqual(meses["2026-11-01"]["by_kind"]["material"], "900000.00")
        self.assertEqual(meses["2026-12-01"]["by_kind"]["equipment"], "7000000.00")

    def test_lo_comprado_se_compara_con_el_contrato(self):
        obra = self.client.get(self.url(TABLERO)).data["by_project"][0]
        self.assertEqual(obra["purchases"], "7900000.00")
        self.assertEqual(obra["contract"], "100000000.00")
        self.assertEqual(obra["pct"], "7.9")

    def test_se_sabe_cuanto_tiene_factura(self):
        datos = self.client.get(self.url(TABLERO)).data["documents"]
        self.assertEqual(datos["formal"], "900000.00")
        self.assertEqual(datos["formal_pct"], "11.4")

    def test_los_equipos_entran_con_lo_que_vence(self):
        register_event(
            AssetEvent(
                asset=self.maquina, type=EVENT_SOAT, date=hoy(),
                due_on=hoy() + dt.timedelta(days=20),
            ),
            self.adm,
        )
        datos = self.client.get(self.url(TABLERO)).data["assets"]
        self.assertEqual(datos["in_use"], 1)
        self.assertEqual(datos["owned_cost"], "320000000.00")
        self.assertEqual(datos["due"][0]["days_left"], 20)

    def test_el_rango_recorta_lo_que_se_ve(self):
        r = self.client.get(self.url(TABLERO), {"from": "2026-12-01"})
        meses = [m["month"] for m in r.data["by_month"]["months"]]
        self.assertEqual(meses, ["2026-12-01"])

    def test_una_fecha_mal_escrita_se_dice(self):
        r = self.client.get(self.url(TABLERO), {"from": "ayer"})
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("from", r.data)

    def test_la_fecha_inicial_no_puede_ser_mayor_que_la_final(self):
        r = self.client.get(self.url(TABLERO), {"from": "2026-12-01", "to": "2026-11-01"})
        self.assertEqual(r.status_code, 400, r.data)
