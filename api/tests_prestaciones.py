"""Las liquidaciones de prestaciones vistas desde la API.

Lo que se comprueba aquí no es el cálculo —eso está en
`payroll/tests_prestaciones.py`— sino cómo se comportan como periodos: qué plan
las habilita, si gastan cupo de nóminas y qué dicen de su costo.
"""
import datetime as dt

from accounts.roles import ADMINISTRADOR
from billing.models import (
    REGIME_CO_FORMAL,
    REGIME_CO_PRIMA,
    REGIME_INFORMAL,
    Plan,
)
from billing.services import activate
from legal.models import LegalParameterSet
from payroll.models import REGIME_CHOICES as REGIMENES_NOMINA
from projects.models import Project
from workers.models import PAY_MONTHLY, Employee

from .testing import TenantAPITestCase

PERIODOS = "payroll/periods/"
SEMESTRE = {"start_date": "2026-07-01", "end_date": "2026-12-31"}


class PrestacionesEnLaApiTests(TenantAPITestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.plan = Plan.objects.create(
            code="co-pro", name="Colombia Pro",
            allowed_regimes=[REGIME_INFORMAL, REGIME_CO_FORMAL, REGIME_CO_PRIMA],
            max_payrolls_per_month=1,
        )
        activate(
            cls.company, cls.plan,
            start_date=dt.date(2026, 1, 1), end_date=dt.date(2027, 1, 1),
        )
        LegalParameterSet.objects.create(
            country="CO", name="Prueba", effective_from=dt.date(2026, 1, 1),
            values={
                "smmlv": "1000000", "auxilio_transporte": "150000",
                "prestaciones": {"prima": "8.33", "intereses_cesantias": "12"},
            },
        )
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.obra = Project.objects.create(name="Torre Chapinero")
        cls.empleado = Employee.objects.create(
            full_name="Ana Gomez", pay_type=PAY_MONTHLY, monthly_salary="1200000",
            hire_date=dt.date(2026, 1, 1),
        )
        cls.obra.employees.add(cls.empleado)

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def crear(self, **extra):
        datos = {**SEMESTRE}
        datos.update(extra)
        return self.client.post(self.url(PERIODOS), datos, format="json")

    def test_se_crea_una_prima_como_cualquier_periodo(self):
        r = self.crear(regime=REGIME_CO_PRIMA)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data["is_benefit_settlement"])
        self.assertFalse(r.data["charges_finance"])

    def test_una_prestacion_fuera_del_plan_se_rechaza(self):
        r = self.crear(regime="co_cesantias")
        self.assertEqual(r.status_code, 409, r.data)
        self.assertEqual(r.data["code"], "regime_not_allowed")

    def test_la_prima_no_gasta_el_cupo_de_nominas_del_mes(self):
        """Con una nómina al mes, pagar la prima no puede dejar sin pagar julio."""
        self.assertEqual(
            self.crear(regime=REGIME_CO_PRIMA).status_code, 201
        )
        mensual = self.client.post(
            self.url(PERIODOS),
            {"start_date": "2026-07-01", "end_date": "2026-07-31", "regime": REGIME_CO_FORMAL},
            format="json",
        )
        self.assertEqual(mensual.status_code, 201, mensual.data)

    def test_la_segunda_nomina_del_mes_sigue_chocando_con_el_tope(self):
        self.client.post(
            self.url(PERIODOS),
            {"start_date": "2026-07-01", "end_date": "2026-07-15", "regime": REGIME_CO_FORMAL},
            format="json",
        )
        segunda = self.client.post(
            self.url(PERIODOS),
            {"start_date": "2026-07-16", "end_date": "2026-07-31", "regime": REGIME_CO_FORMAL},
            format="json",
        )
        self.assertEqual(segunda.status_code, 409, segunda.data)
        self.assertEqual(segunda.data["code"], "plan_limit")

    def test_se_puede_pedir_que_el_costo_vaya_a_finanzas(self):
        r = self.crear(regime=REGIME_CO_PRIMA, posts_expense=True)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(r.data["charges_finance"])

    def test_el_desprendible_de_la_prima_explica_de_donde_sale(self):
        periodo = self.crear(regime=REGIME_CO_PRIMA).data
        self.client.post(self.url(f"{PERIODOS}{periodo['id']}/recalculate/"))

        linea = self.client.get(self.url(f"{PERIODOS}{periodo['id']}/")).data["lines"][0]
        partida = {c["code"]: c for c in linea["concepts"]}["prima_servicios"]
        self.assertEqual(partida["name"], "Prima de servicios")
        self.assertEqual(partida["amount"], "675000.00")
        self.assertIn("180 días", partida["detail"])

    def test_las_dos_que_se_cruzan_avisan_sin_importar_el_orden(self):
        """El aviso de cruce se consulta al mostrar, no se guarda al calcular.

        Guardado en la línea solo lo decía el periodo que se recalculara
        después, y quien cerrara el primero sin volver a recalcularlo no lo
        veía nunca.
        """
        otra = Project.objects.create(name="Remodelación Kennedy")
        otra.employees.add(self.empleado)
        primero = self.crear(regime=REGIME_CO_PRIMA, project=self.obra.pk).data["id"]
        segundo = self.crear(regime=REGIME_CO_PRIMA, project=otra.pk).data["id"]
        self.client.post(self.url(f"{PERIODOS}{primero}/recalculate/"))
        self.client.post(self.url(f"{PERIODOS}{segundo}/recalculate/"))

        for pid, obra in ((primero, "Remodelación Kennedy"), (segundo, "Torre Chapinero")):
            datos = self.client.get(self.url(f"{PERIODOS}{pid}/")).data
            avisos = " ".join(w for l in datos["lines"] for w in l["warnings"])
            self.assertIn("También está en la liquidación", avisos)
            self.assertIn(obra, avisos)

    def test_avisa_aunque_la_otra_no_se_haya_recalculado(self):
        """Una liquidación recién creada no ha pagado nada, pero va a cubrir a
        la misma gente en cuanto alguien pulse «Recalcular»."""
        otra = Project.objects.create(name="Remodelación Kennedy")
        otra.employees.add(self.empleado)
        primero = self.crear(regime=REGIME_CO_PRIMA, project=self.obra.pk).data["id"]
        self.crear(regime=REGIME_CO_PRIMA, project=otra.pk)  # sin recalcular: vacía
        self.client.post(self.url(f"{PERIODOS}{primero}/recalculate/"))

        datos = self.client.get(self.url(f"{PERIODOS}{primero}/")).data
        avisos = " ".join(w for l in datos["lines"] for w in l["warnings"])
        self.assertIn("También está en la liquidación", avisos)
        self.assertIn("Remodelación Kennedy", avisos)

    def test_al_cruzarse_con_una_cerrada_no_manda_a_borrarla(self):
        """Una cerrada no se puede borrar: mandar a hacerlo es mandar a algo
        que el servidor va a negar."""
        pid = self.crear(regime=REGIME_CO_PRIMA).data["id"]
        self.client.post(self.url(f"{PERIODOS}{pid}/recalculate/"))
        self.client.post(self.url(f"{PERIODOS}{pid}/close/"))
        r = self.crear(regime=REGIME_CO_PRIMA, project=self.obra.pk)
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("Está cerrada: si hay que rehacerla, reábrela", str(r.data))
        self.assertNotIn("bórrala", str(r.data))

    def test_se_pueden_listar_solo_las_primas(self):
        self.crear(regime=REGIME_CO_PRIMA)
        self.client.post(
            self.url(PERIODOS),
            {"start_date": "2026-07-01", "end_date": "2026-07-31", "regime": REGIME_CO_FORMAL},
            format="json",
        )
        listado = self.client.get(f"{self.url(PERIODOS)}?regime={REGIME_CO_PRIMA}").data
        self.assertEqual(listado["count"], 1)


class CatalogoDeRegimenesTests(TenantAPITestCase):
    def test_facturacion_y_nomina_conocen_los_mismos_regimenes(self):
        """Las dos listas están repetidas a propósito; separarlas sería un error."""
        from billing.models import REGIME_CHOICES as REGIMENES_PLAN

        self.assertEqual(REGIMENES_PLAN, REGIMENES_NOMINA)

    def test_todo_regimen_declarado_tiene_quien_lo_calcule(self):
        from payroll.regimes import get_regime

        for codigo, _ in REGIMENES_NOMINA:
            self.assertIsNotNone(get_regime(codigo), codigo)


class ReportesDePrestacionesTests(TenantAPITestCase):
    """Los dos documentos que salen de esta fase: el balance y la certificación."""

    company_slug = "andinas"
    company_country = "CO"
    PDF = "application/pdf"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        from accounts.roles import SUPERVISOR

        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.sup = cls.make_user("sup", SUPERVISOR)
        cls.ana = Employee.objects.create(
            full_name="Ana Gomez", document_id="CC-1", pay_type=PAY_MONTHLY,
            monthly_salary="1200000", hire_date=dt.date(2026, 1, 15),
            position="Oficial de obra",
        )

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def test_el_balance_de_prestaciones_se_descarga(self):
        r = self.client.get(
            f"{self.url('reports/benefits/xlsx/')}?date_from=2026-01-01&date_to=2026-12-31"
        )
        self.assertEqual(r.status_code, 200, getattr(r, "data", b""))
        self.assertIn("prestaciones_", r["Content-Disposition"])

    def test_el_balance_exige_el_rango(self):
        self.assertEqual(self.client.get(self.url("reports/benefits/xlsx/")).status_code, 400)

    def test_la_certificacion_laboral_sale_en_pdf(self):
        r = self.client.get(self.url(f"reports/certificate/{self.ana.pk}/"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], self.PDF)
        self.assertEqual(r["Cache-Control"], "no-store")

    def test_la_certificacion_queda_en_la_bitacora(self):
        from accounts.models import AuditLog

        self.client.get(f"{self.url(f'reports/certificate/{self.ana.pk}/')}?salary=1")
        registro = AuditLog.objects.filter(entity="Employee").latest("id")
        self.assertIn("con salario", registro.detail)

    def test_el_supervisor_no_expide_certificaciones(self):
        self.client.force_authenticate(self.sup)
        self.assertEqual(
            self.client.get(self.url(f"reports/certificate/{self.ana.pk}/")).status_code, 403
        )

    def test_no_se_certifica_a_un_trabajador_de_otra_empresa(self):
        from tenants.context import tenant_context
        from tenants.testing import make_company

        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            ajeno = Employee.objects.create(full_name="Carlos Ajeno")
        self.assertEqual(
            self.client.get(self.url(f"reports/certificate/{ajeno.pk}/")).status_code, 404
        )
