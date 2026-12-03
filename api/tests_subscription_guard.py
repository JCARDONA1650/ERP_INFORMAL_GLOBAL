"""Cuando el plan vence, la empresa deja de poder trabajar.

El bloqueo es el otro lado del plan: sin él, los avisos y los topes serían una
recomendación. Lo que se comprueba aquí es que corta de verdad, que no corta de
más, y que al reactivar todo vuelve con los datos intactos.
"""
import datetime as dt

from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.roles import ADMINISTRADOR, SUPERVISOR
from attendance.qr import make_qr_token
from billing.models import Plan
from billing.services import activate, reactivate, suspend
from projects.models import Project
from workers.models import Employee

from .testing import TenantAPITestCase


def plan_simple() -> Plan:
    return Plan.objects.create(code="simple", name="Simple")


class BloqueoPorVencimientoTests(TenantAPITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.plan = plan_simple()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.proyecto = Project.objects.create(name="Obra")
        cls.empleado = Employee.objects.create(full_name="Ana Gomez")
        cls.proyecto.employees.add(cls.empleado)

    def contratar(self, *, vence_hace=None, vence_en=None, gracia=0):
        hoy = timezone.localdate()
        fin = hoy - dt.timedelta(days=vence_hace) if vence_hace else hoy + dt.timedelta(days=vence_en or 30)
        return activate(
            self.company, self.plan,
            start_date=hoy - dt.timedelta(days=60), end_date=fin, grace_days=gracia,
        )

    def test_con_el_plan_vigente_todo_funciona(self):
        self.contratar(vence_en=10)
        self.client.force_authenticate(self.adm)
        self.assertEqual(self.client.get(self.url("projects/")).status_code, 200)

    def test_vencido_responde_402_con_el_detalle(self):
        self.contratar(vence_hace=1)
        self.client.force_authenticate(self.adm)
        r = self.client.get(self.url("projects/"))

        self.assertEqual(r.status_code, 402)
        self.assertEqual(r.json()["code"], "subscription_expired")
        self.assertEqual(r.json()["company"], self.company.slug)
        self.assertIn("end_date", r.json())

    def test_vencido_bloquea_toda_la_empresa(self):
        self.contratar(vence_hace=1)
        self.client.force_authenticate(self.adm)
        for ruta in (
            "employees/", "projects/", "attendance/", "payroll/periods/",
            "finance/incomes/", "dashboard/", "users/", "reports/attendance/xlsx/",
        ):
            with self.subTest(ruta=ruta):
                self.assertEqual(self.client.get(self.url(ruta)).status_code, 402, ruta)

    def test_el_ultimo_dia_todavia_funciona(self):
        """Vencer «hoy» significa que hoy todavía se trabaja."""
        self.contratar(vence_hace=0)
        self.client.force_authenticate(self.adm)
        self.assertEqual(self.client.get(self.url("projects/")).status_code, 200)

    def test_los_dias_de_gracia_aguantan(self):
        self.contratar(vence_hace=2, gracia=3)
        self.client.force_authenticate(self.adm)
        self.assertEqual(self.client.get(self.url("projects/")).status_code, 200)

    def test_pasada_la_gracia_se_bloquea(self):
        self.contratar(vence_hace=4, gracia=3)
        self.client.force_authenticate(self.adm)
        self.assertEqual(self.client.get(self.url("projects/")).status_code, 402)

    def test_suspender_bloquea_aunque_la_fecha_lo_permita(self):
        suscripcion = self.contratar(vence_en=100)
        self.client.force_authenticate(self.adm)
        self.assertEqual(self.client.get(self.url("projects/")).status_code, 200)

        suspend(suscripcion, None, "falta de pago")
        self.assertEqual(self.client.get(self.url("projects/")).status_code, 402)

    def test_reactivar_devuelve_el_acceso_con_los_datos_intactos(self):
        suscripcion = self.contratar(vence_en=100)
        suspend(suscripcion, None)
        self.client.force_authenticate(self.adm)
        self.assertEqual(self.client.get(self.url("projects/")).status_code, 402)

        reactivate(suscripcion, None)
        r = self.client.get(self.url("projects/"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual([p["name"] for p in r.data["results"]], ["Obra"])

    # ── lo que el bloqueo NO debe tocar ──

    def test_mi_plan_sigue_respondiendo_para_poder_explicar_el_bloqueo(self):
        self.contratar(vence_hace=1)
        self.client.force_authenticate(self.adm)
        r = self.client.get(self.url("billing/status/"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.data["subscription"]["is_live"])

    def test_el_inicio_de_sesion_y_el_perfil_siguen_abiertos(self):
        self.contratar(vence_hace=1)
        usuario = get_user_model().objects.get(pk=self.adm.pk)
        usuario.set_password("Clave-Demo-2026")
        usuario.save()

        login = self.client.post(
            "/api/auth/login/", {"username": "adm", "password": "Clave-Demo-2026"}, format="json"
        )
        self.assertEqual(login.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        self.assertEqual(self.client.get("/api/health/").status_code, 200)
        self.client.credentials()

    def test_otra_empresa_no_se_ve_afectada(self):
        from tenants.context import tenant_context
        from tenants.testing import api, make_company

        self.contratar(vence_hace=1)
        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            vecino = self.make_user("adm-otra", ADMINISTRADOR, company=otra)
        self.client.force_authenticate(vecino)
        self.assertEqual(self.client.get(api("projects/", "otra")).status_code, 200)

    def test_una_empresa_sin_plan_no_se_bloquea(self):
        """Antes de que el Super Admin le asigne plan, la empresa trabaja normal."""
        self.client.force_authenticate(self.adm)
        self.assertEqual(self.client.get(self.url("projects/")).status_code, 200)

    # ── la marcación pública también se corta ──

    def test_el_qr_deja_de_funcionar_con_el_plan_vencido(self):
        """Una empresa vencida no debe seguir registrando asistencia: después habría
        que liquidarla."""
        token = make_qr_token(self.proyecto)
        ruta = f"{self.url(f'scan/{self.proyecto.slug}/context/')}?t={token}"
        self.assertEqual(self.client.get(ruta).status_code, 200)

        self.contratar(vence_hace=1)
        self.assertEqual(self.client.get(ruta).status_code, 402)

    def test_el_supervisor_recibe_el_mismo_402(self):
        self.contratar(vence_hace=1)
        supervisor = self.make_user("sup", SUPERVISOR)
        self.client.force_authenticate(supervisor)
        self.assertEqual(self.client.get(self.url("attendance/")).status_code, 402)
