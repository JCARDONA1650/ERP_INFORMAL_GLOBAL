"""Aislamiento entre empresas: el riesgo real de guardar todo en una sola base.

Dos empresas, Alfa (EE. UU.) y Beta (Colombia), con datos propios. Cada prueba
comprueba que quien pertenece a una no alcanza lo de la otra por ninguna vía:

1. Pidiendo la URL de la otra empresa (`/api/t/beta/…`) → 403.
2. Pidiendo un objeto de la otra dentro de la propia URL → 404.
3. Colando el identificador de la otra en el cuerpo de un POST → 400.

Si alguna de estas falla, la plataforma filtra datos entre clientes.
"""
import datetime as dt
from decimal import Decimal

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from attendance.models import Attendance
from attendance.qr import make_qr_token
from finance.models import ProjectExpense, ProjectIncome
from payroll.models import PayrollPeriod
from projects.models import Project
from tenants.context import tenant_context
from workers.models import Employee

from .testing import TenantAPITestCase, api, make_company

TODAY = dt.date(2026, 12, 1)


class CrossCompanyIsolationTests(TenantAPITestCase):
    company_slug = "alfa"
    company_country = "US"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()  # crea Alfa y la deja activa
        cls.alfa = cls.company
        cls.adm_a = cls.make_user("adm-a", ADMINISTRADOR)
        cls.hr_a = cls.make_user("hr-a", RRHH)
        cls.sup_a = cls.make_user("sup-a", SUPERVISOR)
        cls.emp_a = Employee.objects.create(full_name="Ana Alfa", hourly_rate="20")
        cls.proj_a = Project.objects.create(name="Obra Alfa")
        cls.proj_a.employees.add(cls.emp_a)
        cls.proj_a.supervisors.add(cls.sup_a)
        cls.att_a = Attendance.objects.create(
            project=cls.proj_a, employee=cls.emp_a, date=TODAY
        )
        cls.period_a = PayrollPeriod.objects.create(
            start_date=TODAY, end_date=TODAY, created_by=cls.adm_a
        )
        cls.income_a = ProjectIncome.objects.create(
            project=cls.proj_a, date=TODAY, amount=Decimal("100"), created_by=cls.adm_a
        )

        cls.beta_co = make_company("beta", country="CO")
        with tenant_context(cls.beta_co):
            cls.adm_b = cls.make_user("adm-b", ADMINISTRADOR, company=cls.beta_co)
            cls.sup_b = cls.make_user("sup-b", SUPERVISOR, company=cls.beta_co)
            cls.emp_b = Employee.objects.create(full_name="Beto Beta", hourly_rate="30")
            cls.proj_b = Project.objects.create(name="Obra Beta")
            cls.proj_b.employees.add(cls.emp_b)
            cls.proj_b.supervisors.add(cls.sup_b)
            cls.att_b = Attendance.objects.create(
                project=cls.proj_b, employee=cls.emp_b, date=TODAY
            )
            cls.period_b = PayrollPeriod.objects.create(
                start_date=TODAY, end_date=TODAY, created_by=cls.adm_b
            )
            cls.income_b = ProjectIncome.objects.create(
                project=cls.proj_b, date=TODAY, amount=Decimal("500"), created_by=cls.adm_b
            )
            cls.expense_b = ProjectExpense.objects.create(
                project=cls.proj_b, date=TODAY, amount=Decimal("50"), created_by=cls.adm_b
            )

    def beta_url(self, path: str) -> str:
        return api(path, "beta")

    # ── 1. La URL de la otra empresa está cerrada ──

    def test_usuario_de_alfa_no_entra_a_ninguna_ruta_de_beta(self):
        """Una prueba por endpoint: cambiar el slug de la URL no abre nada."""
        self.client.force_authenticate(self.adm_a)
        rutas = [
            "employees/",
            f"employees/{self.emp_b.pk}/",
            "projects/",
            f"projects/{self.proj_b.pk}/",
            f"projects/{self.proj_b.pk}/qr/",
            f"projects/{self.proj_b.pk}/qr-link/",
            f"projects/{self.proj_b.pk}/finance/",
            "attendance/",
            f"attendance/{self.att_b.pk}/",
            f"attendance/{self.att_b.pk}/photo/",
            "attendance/manual/context/",
            "payroll/periods/",
            f"payroll/periods/{self.period_b.pk}/",
            "finance/incomes/",
            "finance/expenses/",
            "finance/overview/",
            f"reports/payroll/{self.period_b.pk}/xlsx/",
            "reports/attendance/xlsx/",
            "reports/finance/ledger/xlsx/",
            f"reports/finance/{self.proj_b.pk}/xlsx/",
            "reports/benefits/xlsx/?date_from=2026-01-01&date_to=2026-12-31",
            f"reports/certificate/{self.emp_b.pk}/",
            "legal/parameters/",
            "payroll/novelties/",
            "purchases/",
            "suppliers/",
            "purchase-categories/",
            "billing/status/",
            "dashboard/",
            "users/",
            f"users/{self.adm_b.pk}/",
            "users/supervisors/",
            "geocode/search/?q=bogota",
        ]
        for ruta in rutas:
            with self.subTest(ruta=ruta):
                self.assertEqual(
                    self.client.get(self.beta_url(ruta)).status_code,
                    403,
                    f"{ruta} no debería responder a un usuario de otra empresa",
                )

    def test_escritura_en_beta_tambien_cerrada(self):
        self.client.force_authenticate(self.adm_a)
        casos = [
            ("post", "employees/", {"full_name": "Intruso"}),
            ("post", "projects/", {"name": "Obra colada"}),
            ("post", "payroll/periods/", {"start_date": "2026-12-01", "end_date": "2026-12-15"}),
            ("post", "finance/incomes/", {"project": self.proj_b.pk, "date": "2026-12-01", "amount": "1"}),
            ("patch", f"employees/{self.emp_b.pk}/", {"position": "x"}),
            ("post", f"users/{self.adm_b.pk}/reset-password/", {}),
            ("post", "payroll/novelties/", {
                "employee": self.emp_b.pk, "kind": "vacaciones",
                "start_date": "2026-12-01", "end_date": "2026-12-05",
            }),
            ("put", "legal/parameters/", {"effective_from": "2026-01-01", "values": {}}),
            ("post", "suppliers/", {"tax_id": "900000", "name": "Colado"}),
            ("post", "purchases/", {
                "date": "2026-12-05", "supplier": 1, "category": 1,
                "project": self.proj_b.pk, "lines": [],
            }),
        ]
        for method, ruta, payload in casos:
            with self.subTest(ruta=f"{method} {ruta}"):
                response = getattr(self.client, method)(self.beta_url(ruta), payload, format="json")
                self.assertEqual(response.status_code, 403, f"{method} {ruta}")

    def test_empresa_inexistente_o_desactivada_es_404(self):
        """Un slug que no existe y uno desactivado responden igual: no se filtra
        qué empresas hay en la plataforma."""
        self.client.force_authenticate(self.adm_a)
        self.assertEqual(self.client.get(api("employees/", "no-existe")).status_code, 404)

        self.beta_co.active = False
        self.beta_co.save()
        self.assertEqual(self.client.get(self.beta_url("employees/")).status_code, 404)
        self.beta_co.active = True
        self.beta_co.save()

    # ── 2. Dentro de la propia empresa, lo ajeno no existe ──

    def test_objetos_de_beta_no_existen_dentro_de_alfa(self):
        self.client.force_authenticate(self.adm_a)
        rutas = [
            f"employees/{self.emp_b.pk}/",
            f"projects/{self.proj_b.pk}/",
            f"attendance/{self.att_b.pk}/",
            f"payroll/periods/{self.period_b.pk}/",
            f"finance/incomes/{self.income_b.pk}/",
            f"finance/expenses/{self.expense_b.pk}/",
            f"reports/payroll/{self.period_b.pk}/xlsx/",
            f"projects/{self.proj_b.pk}/finance/",
        ]
        for ruta in rutas:
            with self.subTest(ruta=ruta):
                self.assertEqual(self.client.get(self.url(ruta)).status_code, 404, ruta)

    def test_los_listados_solo_traen_lo_propio(self):
        self.client.force_authenticate(self.adm_a)
        self.assertEqual(
            [e["full_name"] for e in self.client.get(self.url("employees/")).data["results"]],
            ["Ana Alfa"],
        )
        self.assertEqual(
            [p["name"] for p in self.client.get(self.url("projects/")).data["results"]],
            ["Obra Alfa"],
        )
        self.assertEqual(self.client.get(self.url("attendance/")).data["count"], 1)
        self.assertEqual(self.client.get(self.url("payroll/periods/")).data["count"], 1)
        self.assertEqual(self.client.get(self.url("finance/incomes/")).data["count"], 1)
        usuarios = [u["username"] for u in self.client.get(self.url("users/")).data["results"]]
        self.assertEqual(sorted(usuarios), ["adm-a", "hr-a", "sup-a"])

    # ── 3. El identificador ajeno en el cuerpo tampoco cuela ──

    def test_no_se_puede_asignar_un_trabajador_de_otra_empresa_a_un_proyecto(self):
        self.client.force_authenticate(self.adm_a)
        response = self.client.post(
            self.url("projects/"),
            {"name": "Obra nueva", "employees": [self.emp_b.pk]},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("employees", response.data)

    def test_no_se_puede_asignar_un_supervisor_de_otra_empresa(self):
        self.client.force_authenticate(self.adm_a)
        response = self.client.post(
            self.url("projects/"),
            {"name": "Obra nueva", "supervisors": [self.sup_b.pk]},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("supervisors", response.data)

    def test_no_se_puede_crear_una_nomina_sobre_un_proyecto_de_otra_empresa(self):
        self.client.force_authenticate(self.adm_a)
        response = self.client.post(
            self.url("payroll/periods/"),
            {"start_date": "2026-12-16", "end_date": "2026-12-31", "project": self.proj_b.pk},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("project", response.data)

    def test_no_se_puede_cargar_un_movimiento_a_un_proyecto_de_otra_empresa(self):
        self.client.force_authenticate(self.adm_a)
        response = self.client.post(
            self.url("finance/incomes/"),
            {"project": self.proj_b.pk, "date": "2026-12-01", "amount": "10"},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)

    # ── 4. La marcación pública también está separada ──

    def test_el_qr_de_una_obra_no_sirve_en_otra_empresa(self):
        """El token del QR va firmado contra el proyecto, y el proyecto vive en
        una empresa: pedirlo desde el slug de la otra no encuentra la obra."""
        token = make_qr_token(self.proj_b)
        self.assertEqual(
            self.client.get(f"{self.url(f'scan/{self.proj_b.slug}/context/')}?t={token}").status_code,
            404,
        )

    def test_dos_empresas_pueden_tener_obras_con_el_mismo_nombre(self):
        """Nombre y slug son únicos dentro de la empresa, no en toda la plataforma."""
        with tenant_context(self.beta_co):
            gemela = Project.objects.create(name="Obra Alfa")
        self.assertEqual(gemela.slug, self.proj_a.slug)
        self.assertNotEqual(gemela.pk, self.proj_a.pk)

    def test_dos_empresas_pueden_tener_el_mismo_documento_de_trabajador(self):
        propio = Employee.objects.create(full_name="Carlos Uno", document_id="CC-123")
        with tenant_context(self.beta_co):
            ajeno = Employee.objects.create(full_name="Carlos Dos", document_id="CC-123")
        self.assertEqual(propio.document_id, ajeno.document_id)
        self.assertNotEqual(propio.company_id, ajeno.company_id)


class SuperAdminAccessTests(TenantAPITestCase):
    """El Super Admin es soporte técnico: entra a cualquier empresa, pero sigue
    viendo solo los datos de aquella cuya URL pidió."""

    company_slug = "alfa"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.root = cls.make_user("root", password="x")
        cls.root.is_superuser = cls.root.is_staff = True
        cls.root.save()
        Employee.objects.create(full_name="Ana Alfa")
        cls.beta_co = make_company("beta", country="CO")
        with tenant_context(cls.beta_co):
            Employee.objects.create(full_name="Beto Beta")

    def test_entra_a_las_dos_pero_cada_una_con_lo_suyo(self):
        self.client.force_authenticate(self.root)
        alfa = self.client.get(api("employees/", "alfa"))
        beta = self.client.get(api("employees/", "beta"))
        self.assertEqual([e["full_name"] for e in alfa.data["results"]], ["Ana Alfa"])
        self.assertEqual([e["full_name"] for e in beta.data["results"]], ["Beto Beta"])
