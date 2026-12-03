import datetime as dt
from decimal import Decimal

from django.utils import timezone

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from projects.models import Project
from tenants.testing import TenantTestCase, make_company
from workers.models import Employee

from .models import (
    REGIME_CO_FORMAL,
    REGIME_INFORMAL,
    STATUS_ACTIVE,
    STATUS_CANCELLED,
    STATUS_SUSPENDED,
    Plan,
    PlanPrice,
)
from .services import (
    PlanLimitExceeded,
    RegimeNotAllowed,
    activate,
    assert_regime_allowed,
    check_limit,
    current_subscription,
    is_live,
    plan_of,
    reactivate,
    renew,
    status_for,
    suspend,
    usage_for,
)

HOY = dt.date(2026, 12, 1)


def plan_basico(**extra) -> Plan:
    datos = {
        "code": "basico",
        "name": "Básico",
        "max_projects": 3,
        "max_supervisors": 3,
        "max_admins": 1,
        "max_hr_users": 1,
        "max_employees_total": 25,
        "max_employees_per_project": 10,
        "max_payrolls_per_month": 1,
        "allowed_regimes": [REGIME_INFORMAL],
    }
    datos.update(extra)
    return Plan.objects.create(**datos)


class PlanTests(TenantTestCase):
    def test_un_limite_vacio_es_sin_tope(self):
        plan = plan_basico(max_projects=None)
        self.assertIsNone(plan.limit("max_projects"))

    def test_sin_regimenes_declarados_solo_vale_el_informal(self):
        self.assertEqual(plan_basico(allowed_regimes=[]).regimes(), [REGIME_INFORMAL])

    def test_rechaza_un_regimen_inventado(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            plan_basico(code="raro", allowed_regimes=["marciano"])

    def test_un_plan_se_cotiza_en_pesos_y_en_dolares(self):
        plan = plan_basico()
        PlanPrice.objects.create(plan=plan, currency="COP", interval="monthly", amount="150000.60")
        PlanPrice.objects.create(plan=plan, currency="USD", interval="monthly", amount="49.99")
        precios = {p.currency: p.amount for p in plan.prices.all()}
        # Cada precio se guarda en la unidad de su moneda.
        self.assertEqual(precios["COP"], Decimal("150001"))
        self.assertEqual(precios["USD"], Decimal("49.99"))


class LimiteTests(TenantTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.plan = plan_basico()

    def contratar(self, **extra):
        return activate(self.company, self.plan, start_date=HOY, end_date=HOY + dt.timedelta(days=30), **extra)

    def test_sin_plan_contratado_no_hay_tope(self):
        for i in range(5):
            Project.objects.create(name=f"Obra {i}")
        check_limit(self.company, "max_projects")  # no lanza

    def test_al_llegar_al_tope_se_corta(self):
        self.contratar()
        for i in range(3):
            Project.objects.create(name=f"Obra {i}")
        with self.assertRaises(PlanLimitExceeded) as ctx:
            check_limit(self.company, "max_projects")
        error = ctx.exception
        self.assertEqual((error.limit, error.allowed, error.current), ("max_projects", 3, 3))
        self.assertIn("proyectos", str(error))

    def test_debajo_del_tope_pasa(self):
        self.contratar()
        Project.objects.create(name="Obra 1")
        check_limit(self.company, "max_projects")  # no lanza

    def test_un_limite_sin_tope_nunca_corta(self):
        self.plan.max_projects = None
        self.plan.save()
        self.contratar()
        for i in range(20):
            Project.objects.create(name=f"Obra {i}")
        check_limit(self.company, "max_projects")

    def test_los_proyectos_desactivados_no_cuentan(self):
        self.contratar()
        for i in range(3):
            Project.objects.create(name=f"Obra {i}")
        Project.objects.filter(name="Obra 0").update(active=False)
        check_limit(self.company, "max_projects")  # vuelve a haber cupo

    def test_el_uso_se_mide_por_rol(self):
        self.contratar()
        self.make_user("sup1", SUPERVISOR)
        self.make_user("sup2", SUPERVISOR)
        self.make_user("hr1", RRHH)
        uso = usage_for(self.company)
        self.assertEqual(uso["max_supervisors"], 2)
        self.assertEqual(uso["max_hr_users"], 1)
        self.assertEqual(uso["max_admins"], 0)

    def test_cada_empresa_cuenta_lo_suyo(self):
        self.contratar()
        Project.objects.create(name="Obra propia")
        otra = make_company("otra", country="CO")
        from tenants.context import tenant_context

        with tenant_context(otra):
            Project.objects.create(name="Obra ajena")
        self.assertEqual(usage_for(self.company)["max_projects"], 1)
        self.assertEqual(usage_for(otra)["max_projects"], 1)

    def test_el_regimen_debe_estar_en_el_plan(self):
        self.contratar()
        assert_regime_allowed(self.company, REGIME_INFORMAL)
        with self.assertRaises(RegimeNotAllowed):
            assert_regime_allowed(self.company, REGIME_CO_FORMAL)

    def test_un_plan_que_lo_incluye_si_lo_permite(self):
        self.plan.allowed_regimes = [REGIME_INFORMAL, REGIME_CO_FORMAL]
        self.plan.save()
        self.contratar()
        assert_regime_allowed(self.company, REGIME_CO_FORMAL)


class VigenciaTests(TenantTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.plan = plan_basico()

    def suscribir(self, vence, grace=0):
        return activate(
            self.company, self.plan, start_date=HOY - dt.timedelta(days=30),
            end_date=vence, grace_days=grace,
        )

    def test_vigente_antes_del_vencimiento(self):
        s = self.suscribir(HOY + dt.timedelta(days=5))
        self.assertTrue(s.is_live(HOY))
        self.assertEqual(s.days_left(HOY), 5)

    def test_el_ultimo_dia_todavia_vale(self):
        s = self.suscribir(HOY)
        self.assertTrue(s.is_live(HOY))
        self.assertEqual(s.days_left(HOY), 0)

    def test_al_dia_siguiente_se_bloquea(self):
        s = self.suscribir(HOY - dt.timedelta(days=1))
        self.assertFalse(s.is_live(HOY))
        self.assertEqual(s.days_left(HOY), -1)

    def test_con_dias_de_gracia_se_aguanta(self):
        s = self.suscribir(HOY - dt.timedelta(days=2), grace=3)
        self.assertTrue(s.is_live(HOY))
        self.assertTrue(s.in_grace(HOY))

    def test_pasada_la_gracia_se_bloquea(self):
        s = self.suscribir(HOY - dt.timedelta(days=4), grace=3)
        self.assertFalse(s.is_live(HOY))

    def test_suspendida_no_vale_aunque_la_fecha_lo_permita(self):
        s = self.suscribir(HOY + dt.timedelta(days=30))
        suspend(s, None, "falta de pago")
        s.refresh_from_db()
        self.assertEqual(s.status, STATUS_SUSPENDED)
        self.assertFalse(s.is_live(HOY))

    def test_reactivar_devuelve_el_acceso(self):
        s = self.suscribir(HOY + dt.timedelta(days=30))
        suspend(s, None)
        reactivate(s, None)
        s.refresh_from_db()
        self.assertEqual(s.status, STATUS_ACTIVE)
        self.assertTrue(s.is_live(HOY))

    def test_renovar_corre_la_fecha_y_levanta_la_suspension(self):
        s = self.suscribir(HOY - dt.timedelta(days=1))
        suspend(s, None)
        renew(s, HOY + dt.timedelta(days=30), None)
        s.refresh_from_db()
        self.assertEqual(s.status, STATUS_ACTIVE)
        self.assertTrue(s.is_live(HOY))

    def test_una_empresa_sin_plan_no_queda_bloqueada(self):
        """Antes de que el Super Admin le asigne plan, la empresa debe poder operar."""
        self.assertTrue(is_live(self.company, HOY))

    def test_cambiar_de_plan_cancela_el_anterior(self):
        primera = self.suscribir(HOY + dt.timedelta(days=10))
        otro = plan_basico(code="pro", name="Pro", max_projects=10)
        segunda = activate(self.company, otro, start_date=HOY, end_date=HOY + dt.timedelta(days=30))
        primera.refresh_from_db()
        self.assertEqual(primera.status, STATUS_CANCELLED)
        self.assertEqual(current_subscription(self.company), segunda)
        self.assertEqual(plan_of(self.company), otro)

    def test_cada_movimiento_queda_registrado(self):
        s = self.suscribir(HOY + dt.timedelta(days=10))
        suspend(s, None, "falta de pago")
        renew(s, HOY + dt.timedelta(days=40), None)
        acciones = list(s.events.order_by("id").values_list("action", flat=True))
        self.assertEqual(acciones, ["activar", "suspender", "renovar"])

    def test_el_precio_se_congela_al_contratar(self):
        PlanPrice.objects.create(plan=self.plan, currency="USD", interval="monthly", amount="49.99")
        s = self.suscribir(HOY + dt.timedelta(days=30))
        self.assertEqual(s.price_amount, Decimal("49.99"))
        # Sube la tarifa del plan: la empresa sigue con la que acepto.
        self.plan.prices.update(amount=Decimal("79.99"))
        s.refresh_from_db()
        self.assertEqual(s.price_amount, Decimal("49.99"))


class EstadoDelPlanTests(TenantTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.plan = plan_basico()

    def test_sin_plan_lo_dice(self):
        datos = status_for(self.company)
        self.assertFalse(datos["has_plan"])

    def test_con_plan_trae_uso_y_topes(self):
        activate(self.company, self.plan, start_date=HOY, end_date=HOY + dt.timedelta(days=30))
        Project.objects.create(name="Obra 1")
        Employee.objects.create(full_name="Ana Gomez")
        datos = status_for(self.company)

        self.assertTrue(datos["has_plan"])
        self.assertEqual(datos["plan"]["code"], "basico")
        topes = {t["limit"]: t for t in datos["limits"]}
        self.assertEqual((topes["max_projects"]["used"], topes["max_projects"]["allowed"]), (1, 3))
        self.assertEqual(
            (topes["max_employees_total"]["used"], topes["max_employees_total"]["allowed"]), (1, 25)
        )

    def test_trae_los_dias_que_faltan(self):
        activate(
            self.company, self.plan,
            start_date=timezone.localdate(),
            end_date=timezone.localdate() + dt.timedelta(days=7),
        )
        datos = status_for(self.company)
        self.assertEqual(datos["subscription"]["days_left"], 7)
        self.assertTrue(datos["subscription"]["is_live"])


class UsoPorProyectoTests(TenantTestCase):
    """El tope «trabajadores por proyecto» se mide contra la obra más cargada."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.plan = plan_basico()
        activate(cls.company, cls.plan, start_date=HOY, end_date=HOY + dt.timedelta(days=30))

    def test_sin_proyectos_el_uso_es_cero(self):
        self.assertEqual(usage_for(self.company)["max_employees_per_project"], 0)

    def test_se_informa_la_obra_con_mas_trabajadores(self):
        grande = Project.objects.create(name="Grande")
        pequena = Project.objects.create(name="Pequeña")
        trabajadores = [Employee.objects.create(full_name=f"Persona {c}") for c in "ABCD"]
        grande.employees.set(trabajadores[:3])
        pequena.employees.set(trabajadores[3:])
        self.assertEqual(usage_for(self.company)["max_employees_per_project"], 3)

    def test_las_obras_desactivadas_no_cuentan(self):
        obra = Project.objects.create(name="Cerrada")
        obra.employees.set([Employee.objects.create(full_name="Ana Gomez")])
        Project.objects.filter(pk=obra.pk).update(active=False)
        self.assertEqual(usage_for(self.company)["max_employees_per_project"], 0)
