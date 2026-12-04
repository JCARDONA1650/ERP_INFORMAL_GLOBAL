"""Novedades de nómina a través de la API."""
import datetime as dt
from decimal import Decimal

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from payroll.novelties import INCAPACIDAD_GENERAL, VACACIONES, PayrollNovelty
from tenants.context import tenant_context
from tenants.testing import api, make_company
from workers.models import PAY_MONTHLY, Employee

from .testing import TenantAPITestCase

RUTA = "payroll/novelties/"


class NovedadesApiTests(TenantAPITestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.hr = cls.make_user("hr", RRHH)
        cls.sup = cls.make_user("sup", SUPERVISOR)
        cls.empleado = Employee.objects.create(
            full_name="Ana Gomez", pay_type=PAY_MONTHLY, monthly_salary="1200000"
        )

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.hr)

    def crear(self, **extra):
        datos = {
            "employee": self.empleado.pk,
            "kind": INCAPACIDAD_GENERAL,
            "start_date": "2026-12-01",
            "end_date": "2026-12-03",
        }
        datos.update(extra)
        return self.client.post(self.url(RUTA), datos, format="json")

    def test_recursos_humanos_registra_una_novedad(self):
        r = self.crear()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["days"], 3)
        self.assertEqual(r.data["employee_name"], "Ana Gomez")

    def test_si_no_se_indica_se_usa_el_porcentaje_de_la_ley(self):
        r = self.crear()
        self.assertEqual(Decimal(r.data["percentage"]), Decimal("66.67"))

    def test_las_vacaciones_se_pagan_completas_por_defecto(self):
        r = self.crear(kind=VACACIONES)
        self.assertEqual(Decimal(r.data["percentage"]), Decimal("100.00"))

    def test_el_porcentaje_se_puede_fijar_a_mano(self):
        r = self.crear(percentage="80")
        self.assertEqual(Decimal(r.data["percentage"]), Decimal("80.00"))

    def test_las_fechas_al_reves_se_rechazan(self):
        r = self.crear(start_date="2026-12-10", end_date="2026-12-01")
        self.assertEqual(r.status_code, 400)
        self.assertIn("end_date", r.data)

    def test_el_supervisor_no_las_toca(self):
        self.client.force_authenticate(self.sup)
        self.assertEqual(self.client.get(self.url(RUTA)).status_code, 403)
        self.assertEqual(self.crear().status_code, 403)

    def test_se_filtran_por_trabajador_y_por_rango(self):
        self.crear()
        otra = Employee.objects.create(full_name="Beto Ruiz")
        self.crear(employee=otra.pk, start_date="2026-11-01", end_date="2026-11-02")

        propias = self.client.get(f"{self.url(RUTA)}?employee={self.empleado.pk}").data
        self.assertEqual(propias["count"], 1)

        diciembre = self.client.get(f"{self.url(RUTA)}?from=2026-12-01&to=2026-12-31").data
        self.assertEqual(diciembre["count"], 1)

    def test_no_se_puede_registrar_sobre_un_trabajador_de_otra_empresa(self):
        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            ajeno = Employee.objects.create(full_name="Carlos Ajeno")
        r = self.crear(employee=ajeno.pk)
        self.assertEqual(r.status_code, 400, r.data)

    def test_las_novedades_de_otra_empresa_no_se_ven(self):
        self.crear()
        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            vecino = self.make_user("hr-otra", RRHH, company=otra)
        self.client.force_authenticate(vecino)
        self.assertEqual(self.client.get(api(RUTA, "otra")).data["count"], 0)

    def test_se_puede_corregir_y_borrar(self):
        creada = self.crear().data
        r = self.client.patch(
            self.url(f"{RUTA}{creada['id']}/"), {"end_date": "2026-12-05"}, format="json"
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["days"], 5)

        self.assertEqual(self.client.delete(self.url(f"{RUTA}{creada['id']}/")).status_code, 204)
        self.assertEqual(PayrollNovelty.objects.count(), 0)


class FichaDelTrabajadorTests(TenantAPITestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)

    def test_se_pueden_guardar_los_datos_de_la_nomina_formal(self):
        self.client.force_authenticate(self.adm)
        r = self.client.post(
            self.url("employees/"),
            {
                "full_name": "Ana Gomez",
                "pay_type": "monthly",
                "monthly_salary": "1200000",
                "contract_type": "indefinido",
                "arl_risk_class": "v",
                "eps": "Sura",
                "hire_date": "2026-01-15",
            },
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["monthly_salary"], "1200000.00")
        self.assertEqual(r.data["arl_risk_class"], "v")
        self.assertEqual(r.data["hire_date"], "2026-01-15")

    def test_el_retiro_no_puede_ser_anterior_al_ingreso(self):
        self.client.force_authenticate(self.adm)
        r = self.client.post(
            self.url("employees/"),
            {"full_name": "Beto Ruiz", "hire_date": "2026-06-01", "termination_date": "2026-01-01"},
            format="json",
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("termination_date", r.data)

    def test_una_empresa_de_estados_unidos_puede_ignorarlos(self):
        """Los campos colombianos son opcionales: no estorban donde no aplican."""
        usa = make_company("ambugroup", country="US")
        with tenant_context(usa):
            jefe = self.make_user("adm-us", ADMINISTRADOR, company=usa)
        self.client.force_authenticate(jefe)
        r = self.client.post(
            api("employees/", "ambugroup"),
            {"full_name": "John Smith", "initial_rate": "20"},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["contract_type"], "")
