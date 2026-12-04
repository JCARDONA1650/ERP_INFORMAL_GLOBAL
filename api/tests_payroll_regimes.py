"""El modo de liquidación se elige al crear el periodo y lo limita el plan."""
import datetime as dt

from accounts.roles import ADMINISTRADOR
from attendance.models import Attendance
from billing.models import REGIME_CO_FORMAL, REGIME_INFORMAL, REGIME_US_HOURLY, Plan
from billing.services import activate
from django.utils import timezone
from legal.models import LegalParameterSet
from projects.models import Project
from workers.models import Employee

from .testing import TenantAPITestCase

LUNES = dt.date(2026, 12, 7)
PERIODOS = "payroll/periods/"


class RegimenEnLaApiTests(TenantAPITestCase):
    company_country = "US"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.plan = Plan.objects.create(
            code="us-pro", name="US Pro",
            allowed_regimes=[REGIME_INFORMAL, REGIME_US_HOURLY],
        )
        activate(
            cls.company, cls.plan,
            start_date=LUNES, end_date=LUNES + dt.timedelta(days=365),
        )
        LegalParameterSet.objects.create(
            country="US", name="EE. UU. prueba", effective_from=dt.date(2026, 1, 1),
            values={
                "overtime": {"weekly_threshold_hours": "40", "multiplier": "1.5"},
                "minimum_wage": {"federal": "7.25", "by_state": {"FL": "15.00"},
                                 "default_state": "FL"},
            },
        )
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.proyecto = Project.objects.create(name="Obra")
        cls.empleado = Employee.objects.create(full_name="Ana Gomez", hourly_rate="20")
        cls.proyecto.employees.add(cls.empleado)
        # 45 horas en la semana: 5 por encima del umbral de la FLSA.
        tz = timezone.get_current_timezone()
        for i in range(5):
            dia = LUNES + dt.timedelta(days=i)
            entrada = dt.datetime(dia.year, dia.month, dia.day, 7, tzinfo=tz)
            Attendance.objects.create(
                project=cls.proyecto, employee=cls.empleado, date=dia,
                check_in=entrada, check_out=entrada + dt.timedelta(hours=9),
                manual_minutes=9 * 60, manual_note="horas de la prueba",
            )

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def crear(self, **extra):
        datos = {"start_date": LUNES.isoformat(), "end_date": (LUNES + dt.timedelta(days=6)).isoformat()}
        datos.update(extra)
        return self.client.post(self.url(PERIODOS), datos, format="json")

    def test_por_defecto_el_periodo_es_informal(self):
        r = self.crear()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["regime"], REGIME_INFORMAL)

    def test_se_puede_elegir_un_regimen_del_plan(self):
        r = self.crear(regime=REGIME_US_HOURLY)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["regime"], REGIME_US_HOURLY)

    def test_un_regimen_fuera_del_plan_se_rechaza(self):
        r = self.crear(regime=REGIME_CO_FORMAL)
        self.assertEqual(r.status_code, 409, r.data)
        self.assertEqual(r.data["code"], "regime_not_allowed")
        self.assertEqual(r.data["regime"], REGIME_CO_FORMAL)

    def test_un_regimen_inventado_no_pasa_la_validacion(self):
        self.assertEqual(self.crear(regime="marciano").status_code, 400)

    def test_el_detalle_trae_las_partidas_del_calculo(self):
        periodo = self.crear(regime=REGIME_US_HOURLY).data
        self.client.post(self.url(f"{PERIODOS}{periodo['id']}/recalculate/"))

        detalle = self.client.get(self.url(f"{PERIODOS}{periodo['id']}/")).data
        linea = detalle["lines"][0]
        partidas = {c["code"]: c for c in linea["concepts"]}

        self.assertEqual(linea["base_amount"], "950.00")
        self.assertEqual(partidas["regular_hours"]["quantity"], "40.0000")
        self.assertEqual(partidas["overtime_hours"]["quantity"], "5.0000")
        self.assertEqual(partidas["overtime_hours"]["amount"], "150.00")
        self.assertEqual(partidas["overtime_hours"]["name"], "Horas extra")

    def test_el_informal_no_paga_extras_con_la_misma_asistencia(self):
        periodo = self.crear().data
        self.client.post(self.url(f"{PERIODOS}{periodo['id']}/recalculate/"))

        detalle = self.client.get(self.url(f"{PERIODOS}{periodo['id']}/")).data
        linea = detalle["lines"][0]
        self.assertEqual(linea["base_amount"], "900.00")
        self.assertEqual([c["code"] for c in linea["concepts"]], ["regular_hours"])

    def test_los_avisos_del_calculo_llegan_a_la_pantalla(self):
        Employee.objects.filter(pk=self.empleado.pk).update(hourly_rate="10")
        periodo = self.crear(regime=REGIME_US_HOURLY).data
        self.client.post(self.url(f"{PERIODOS}{periodo['id']}/recalculate/"))

        linea = self.client.get(self.url(f"{PERIODOS}{periodo['id']}/")).data["lines"][0]
        self.assertTrue(any("salario mínimo" in a for a in linea["warnings"]))

    def test_sin_plan_contratado_solo_vale_el_informal(self):
        from billing.models import Subscription

        Subscription.objects.all().delete()
        self.assertEqual(self.crear().status_code, 201)
        self.assertEqual(self.crear(regime=REGIME_US_HOURLY, start_date="2027-01-04",
                                    end_date="2027-01-10").status_code, 409)
