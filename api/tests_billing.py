"""Los límites del plan se aplican en el servidor, no en la pantalla.

Cada prueba llama a la API como lo haría cualquiera con el token en la mano: si
el tope solo estuviera en el frontend, aquí pasaría igual.
"""
import datetime as dt

from django.contrib.auth import get_user_model

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from billing.models import REGIME_INFORMAL, Plan, PlanPrice
from billing.services import activate
from projects.models import Project
from tenants.models import ROLE_ADMINISTRADOR, Membership
from workers.models import Employee

from .testing import TenantAPITestCase

HOY = dt.date(2026, 12, 1)
ADMIN = "/api/admin"


def plan_pequeno(**extra) -> Plan:
    datos = {
        "code": "mini",
        "name": "Mini",
        "max_projects": 2,
        "max_supervisors": 1,
        "max_admins": 1,
        "max_hr_users": 1,
        "max_employees_total": 3,
        "max_employees_per_project": 2,
        "max_payrolls_per_month": 1,
        "allowed_regimes": [REGIME_INFORMAL],
    }
    datos.update(extra)
    return Plan.objects.create(**datos)


class LimitesEnLaApiTests(TenantAPITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.plan = plan_pequeno()
        activate(
            cls.company, cls.plan,
            start_date=HOY, end_date=HOY + dt.timedelta(days=365),
        )
        cls.adm = cls.make_user("adm", ADMINISTRADOR)

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    # ── proyectos ──

    def test_al_pasar_del_tope_de_proyectos_responde_409_con_el_detalle(self):
        for i in range(2):
            self.client.post(self.url("projects/"), {"name": f"Obra {i}"}, format="json")
        r = self.client.post(self.url("projects/"), {"name": "Obra 3"}, format="json")

        self.assertEqual(r.status_code, 409, r.data)
        self.assertEqual(r.data["code"], "plan_limit")
        self.assertEqual(r.data["limit"], "max_projects")
        self.assertEqual((r.data["allowed"], r.data["current"]), (2, 2))
        self.assertEqual(r.data["plan"], "mini")
        self.assertIn("Mini", r.data["detail"])

    def test_desactivar_un_proyecto_libera_cupo(self):
        ids = [
            self.client.post(self.url("projects/"), {"name": f"Obra {i}"}, format="json").data["id"]
            for i in range(2)
        ]
        self.client.patch(self.url(f"projects/{ids[0]}/"), {"active": False}, format="json")
        r = self.client.post(self.url("projects/"), {"name": "Obra 3"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)

    def test_reactivar_un_proyecto_vuelve_a_consumir_cupo(self):
        ids = [
            self.client.post(self.url("projects/"), {"name": f"Obra {i}"}, format="json").data["id"]
            for i in range(2)
        ]
        self.client.patch(self.url(f"projects/{ids[0]}/"), {"active": False}, format="json")
        self.client.post(self.url("projects/"), {"name": "Obra 3"}, format="json")
        r = self.client.patch(self.url(f"projects/{ids[0]}/"), {"active": True}, format="json")
        self.assertEqual(r.status_code, 409, r.data)

    def test_tope_de_trabajadores_por_proyecto(self):
        trabajadores = [Employee.objects.create(full_name=f"Persona {c}").pk for c in "ABC"]
        r = self.client.post(
            self.url("projects/"), {"name": "Obra", "employees": trabajadores}, format="json"
        )
        self.assertEqual(r.status_code, 409, r.data)
        self.assertEqual(r.data["limit"], "max_employees_per_project")

        ok = self.client.post(
            self.url("projects/"), {"name": "Obra", "employees": trabajadores[:2]}, format="json"
        )
        self.assertEqual(ok.status_code, 201, ok.data)

    # ── trabajadores ──

    def test_tope_de_trabajadores(self):
        for c in "ABC":
            self.client.post(self.url("employees/"), {"full_name": f"Persona {c}"}, format="json")
        r = self.client.post(self.url("employees/"), {"full_name": "Persona D"}, format="json")
        self.assertEqual(r.status_code, 409, r.data)
        self.assertEqual(r.data["limit"], "max_employees_total")

    def test_reactivar_un_trabajador_consume_cupo(self):
        ids = [
            self.client.post(self.url("employees/"), {"full_name": f"Persona {c}"}, format="json").data["id"]
            for c in "ABC"
        ]
        self.client.post(self.url(f"employees/{ids[0]}/deactivate/"))
        self.client.post(self.url("employees/"), {"full_name": "Persona D"}, format="json")
        r = self.client.post(self.url(f"employees/{ids[0]}/activate/"))
        self.assertEqual(r.status_code, 409, r.data)

    # ── usuarios por rol ──

    def test_cada_rol_tiene_su_cupo(self):
        r = self.client.post(
            self.url("users/"), {"username": "sup1", "role": SUPERVISOR}, format="json"
        )
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.post(
            self.url("users/"), {"username": "sup2", "role": SUPERVISOR}, format="json"
        )
        self.assertEqual(r.status_code, 409, r.data)
        self.assertEqual(r.data["limit"], "max_supervisors")

        # RRHH tiene su propio cupo, todavía libre.
        r = self.client.post(self.url("users/"), {"username": "hr1", "role": RRHH}, format="json")
        self.assertEqual(r.status_code, 201, r.data)

    def test_cambiar_de_rol_respeta_el_cupo_del_rol_de_destino(self):
        self.client.post(self.url("users/"), {"username": "sup1", "role": SUPERVISOR}, format="json")
        hr = self.client.post(
            self.url("users/"), {"username": "hr1", "role": RRHH}, format="json"
        ).data
        r = self.client.patch(
            self.url(f"users/{hr['id']}/"), {"role": SUPERVISOR}, format="json"
        )
        self.assertEqual(r.status_code, 409, r.data)
        self.assertEqual(r.data["limit"], "max_supervisors")

    # ── nóminas al mes ──

    def test_tope_de_nominas_al_mes(self):
        primera = self.client.post(
            self.url("payroll/periods/"),
            {"start_date": "2026-12-01", "end_date": "2026-12-15"},
            format="json",
        )
        self.assertEqual(primera.status_code, 201, primera.data)
        segunda = self.client.post(
            self.url("payroll/periods/"),
            {"start_date": "2026-12-16", "end_date": "2026-12-31"},
            format="json",
        )
        self.assertEqual(segunda.status_code, 409, segunda.data)
        self.assertEqual(segunda.data["limit"], "max_payrolls_per_month")

    def test_el_mes_siguiente_vuelve_a_haber_cupo(self):
        self.client.post(
            self.url("payroll/periods/"),
            {"start_date": "2026-12-01", "end_date": "2026-12-15"},
            format="json",
        )
        otro_mes = self.client.post(
            self.url("payroll/periods/"),
            {"start_date": "2027-01-01", "end_date": "2027-01-15"},
            format="json",
        )
        # El tope cuenta las nóminas del mes en curso; enero no consume el cupo de diciembre.
        self.assertEqual(otro_mes.status_code, 201, otro_mes.data)


class SinPlanTests(TenantAPITestCase):
    """Una empresa recién creada, antes de que le asignen plan, trabaja sin topes."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)

    def test_sin_plan_no_hay_limite(self):
        self.client.force_authenticate(self.adm)
        for i in range(6):
            r = self.client.post(self.url("projects/"), {"name": f"Obra {i}"}, format="json")
            self.assertEqual(r.status_code, 201, r.data)


class EstadoDelPlanApiTests(TenantAPITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.plan = plan_pequeno()
        PlanPrice.objects.create(plan=cls.plan, currency="USD", interval="monthly", amount="49.99")
        activate(cls.company, cls.plan, start_date=HOY, end_date=HOY + dt.timedelta(days=365))
        cls.adm = cls.make_user("adm", ADMINISTRADOR)
        cls.sup = cls.make_user("sup", SUPERVISOR)
        Project.objects.create(name="Obra 1")

    def test_el_administrador_ve_su_plan_con_uso_y_precio(self):
        self.client.force_authenticate(self.adm)
        r = self.client.get(self.url("billing/status/"))
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["has_plan"])
        self.assertEqual(r.data["plan"]["code"], "mini")
        topes = {t["limit"]: t for t in r.data["limits"]}
        self.assertEqual((topes["max_projects"]["used"], topes["max_projects"]["allowed"]), (1, 2))
        self.assertEqual(r.data["subscription"]["price_currency"], "USD")

    def test_el_supervisor_ve_la_vigencia_pero_no_el_precio(self):
        self.client.force_authenticate(self.sup)
        r = self.client.get(self.url("billing/status/"))
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn("days_left", r.data["subscription"])
        self.assertNotIn("price_amount", r.data["subscription"])

    def test_sin_sesion_no_se_ve(self):
        self.assertEqual(self.client.get(self.url("billing/status/")).status_code, 401)


class PanelSuperAdminTests(TenantAPITestCase):
    """El panel vive fuera de las empresas: solo entra el equipo de la plataforma."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.root = get_user_model().objects.create_superuser("root", password="x")
        cls.adm = cls.make_user("adm", ADMINISTRADOR)

    def test_un_administrador_de_empresa_no_entra(self):
        self.client.force_authenticate(self.adm)
        for ruta in ("plans/", "companies/", "overview/"):
            self.assertEqual(self.client.get(f"{ADMIN}/{ruta}").status_code, 403, ruta)

    def test_sin_sesion_tampoco(self):
        self.assertEqual(self.client.get(f"{ADMIN}/plans/").status_code, 401)

    def test_crear_una_empresa_no_obliga_a_teclear_lo_que_decide_el_pais(self):
        """Moneda, zona horaria e idioma salen del país: pedirlos permitiría una
        empresa de Florida que cobra en pesos."""
        self.client.force_authenticate(self.root)
        r = self.client.post(
            f"{ADMIN}/companies/",
            {"name": "AmbuGroup LLC", "slug": "ambugroup", "country": "US"},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["currency"], "USD")
        self.assertEqual(r.data["timezone"], "America/New_York")
        self.assertEqual(r.data["language"], "en")

    def test_una_moneda_inventada_se_rechaza_con_400(self):
        self.client.force_authenticate(self.root)
        r = self.client.post(
            f"{ADMIN}/companies/",
            {"name": "Rara", "slug": "rara", "country": "US", "currency": "XXX"},
            format="json",
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("currency", r.data)

    def test_crea_un_plan_y_lo_cotiza_en_dos_monedas(self):
        self.client.force_authenticate(self.root)
        r = self.client.post(
            f"{ADMIN}/plans/",
            {
                "code": "co-basico",
                "name": "Colombia Básico",
                "country": "CO",
                "max_projects": 3,
                "max_payrolls_per_month": 1,
                "allowed_regimes": [REGIME_INFORMAL],
            },
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        plan_id = r.data["id"]

        for moneda, importe in (("COP", "150000"), ("USD", "49.99")):
            p = self.client.post(
                f"{ADMIN}/plans/{plan_id}/prices/",
                {"currency": moneda, "interval": "monthly", "amount": importe},
                format="json",
            )
            self.assertEqual(p.status_code, 201, p.data)

        detalle = self.client.get(f"{ADMIN}/plans/{plan_id}/").data
        self.assertEqual({p["currency"] for p in detalle["prices"]}, {"COP", "USD"})

        # El listado viene paginado como el resto de la API.
        listado = self.client.get(f"{ADMIN}/plans/").data
        self.assertIn("results", listado)
        self.assertEqual([p["code"] for p in listado["results"]], ["co-basico"])

    def test_el_listado_de_empresas_viene_paginado_con_su_plan(self):
        self.client.force_authenticate(self.root)
        plan = plan_pequeno()
        activate(self.company, plan, start_date=HOY, end_date=HOY + dt.timedelta(days=30))

        listado = self.client.get(f"{ADMIN}/companies/").data
        self.assertIn("results", listado)
        fila = next(c for c in listado["results"] if c["slug"] == self.company.slug)
        self.assertEqual(fila["subscription"]["plan_code"], "mini")
        self.assertIn("max_projects", fila["usage"])

    def test_ciclo_completo_de_una_suscripcion(self):
        self.client.force_authenticate(self.root)
        plan = plan_pequeno()

        alta = self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/activate/",
            {"plan": plan.code, "start_date": "2026-12-01", "end_date": "2026-12-31", "grace_days": 3},
            format="json",
        )
        self.assertEqual(alta.status_code, 201, alta.data)
        self.assertEqual(alta.data["status"], "active")
        self.assertEqual(alta.data["end_date"], "2026-12-31")

        renovacion = self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/renew/", {"until": "2027-03-31"}, format="json"
        )
        self.assertEqual(renovacion.status_code, 200, renovacion.data)
        self.assertEqual(renovacion.data["end_date"], "2027-03-31")

        suspension = self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/suspend/", {"reason": "falta de pago"}, format="json"
        )
        self.assertEqual(suspension.data["status"], "suspended")

        reactivacion = self.client.post(f"{ADMIN}/companies/{self.company.slug}/reactivate/")
        self.assertEqual(reactivacion.data["status"], "active")

        eventos = self.client.get(f"{ADMIN}/companies/{self.company.slug}/events/").data
        self.assertEqual(
            sorted(e["action"] for e in eventos),
            ["activar", "reactivar", "renovar", "suspender"],
        )

    def test_no_se_puede_renovar_hacia_atras(self):
        self.client.force_authenticate(self.root)
        plan = plan_pequeno()
        self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/activate/",
            {"plan": plan.code, "start_date": "2026-12-01", "end_date": "2026-12-31"},
            format="json",
        )
        r = self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/renew/", {"until": "2026-12-15"}, format="json"
        )
        self.assertEqual(r.status_code, 400, r.data)

    def test_renovar_una_empresa_sin_plan_es_404(self):
        self.client.force_authenticate(self.root)
        r = self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/renew/", {"until": "2027-01-01"}, format="json"
        )
        self.assertEqual(r.status_code, 404)

    def test_la_ficha_de_la_empresa_trae_su_plan_y_su_uso(self):
        self.client.force_authenticate(self.root)
        plan = plan_pequeno()
        activate(self.company, plan, start_date=HOY, end_date=HOY + dt.timedelta(days=30))
        Project.objects.create(name="Obra 1")

        ficha = self.client.get(f"{ADMIN}/companies/{self.company.slug}/").data
        self.assertEqual(ficha["subscription"]["plan_code"], "mini")
        self.assertEqual(ficha["usage"]["max_projects"], 1)
        self.assertEqual(ficha["members"], 1)

    def test_una_empresa_nueva_nace_sin_administrador_y_se_le_puede_crear_el_primero(self):
        """Era el agujero del panel: se creaba la empresa, se le asignaba plan y
        no había forma de que entrara nadie sin ir a la consola."""
        self.client.force_authenticate(self.root)
        self.client.post(
            f"{ADMIN}/companies/",
            {"name": "Constructora Nueva", "slug": "nueva", "country": "CO"},
            format="json",
        )
        ficha = self.client.get(f"{ADMIN}/companies/nueva/").data
        self.assertEqual(ficha["admins"], 0)
        self.assertEqual(self.client.get(f"{ADMIN}/companies/nueva/admins/").data, [])

        alta = self.client.post(
            f"{ADMIN}/companies/nueva/admins/",
            {"username": "nueva.admin", "first_name": "Luz", "email": "luz@nueva.co"},
            format="json",
        )
        self.assertEqual(alta.status_code, 201, alta.data)
        temporal = alta.data["temp_password"]
        self.assertTrue(temporal)
        self.assertTrue(alta.data["must_change_password"])

        # Queda como Administradora de esa empresa y de ninguna otra.
        usuario = get_user_model().objects.get(username="nueva.admin")
        membresias = Membership.objects.filter(user=usuario)
        self.assertEqual([(m.company.slug, m.role, m.active) for m in membresias],
                         [("nueva", ROLE_ADMINISTRADOR, True)])
        self.assertEqual(self.client.get(f"{ADMIN}/companies/nueva/").data["admins"], 1)

        # Y la contraseña temporal sirve para entrar de verdad.
        self.client.force_authenticate(None)
        entrada = self.client.post(
            "/api/auth/login/", {"username": "nueva.admin", "password": temporal}, format="json"
        )
        self.assertEqual(entrada.status_code, 200, entrada.data)

    def test_el_nombre_de_usuario_repetido_se_rechaza_con_400(self):
        self.client.force_authenticate(self.root)
        r = self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/admins/",
            {"username": "adm"}, format="json",
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("Ya existe", r.data["detail"])

    def test_el_alta_del_administrador_respeta_el_cupo_del_plan(self):
        self.client.force_authenticate(self.root)
        activate(self.company, plan_pequeno(), start_date=HOY, end_date=HOY + dt.timedelta(days=30))
        # El plan pequeño admite un solo Administrador, y `adm` ya lo ocupa.
        r = self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/admins/",
            {"username": "otro.admin"}, format="json",
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertFalse(get_user_model().objects.filter(username="otro.admin").exists())

    def test_el_tope_se_lo_dice_al_super_admin_en_singular_y_con_la_salida(self):
        """Lo lee quien **es** la plataforma: mandarle a contactarse consigo
        mismo no le dice qué hacer, y «1 administradores» se lee como un error
        de la aplicación justo cuando hay que creerle."""
        self.client.force_authenticate(self.root)
        activate(self.company, plan_pequeno(), start_date=HOY, end_date=HOY + dt.timedelta(days=30))
        r = self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/admins/",
            {"username": "otro.admin"}, format="json",
        )
        self.assertIn("1 administrador.", r.data["detail"])
        self.assertNotIn("administradores", r.data["detail"])
        self.assertNotIn("contacta al administrador de la plataforma", r.data["detail"].lower())
        self.assertIn("Cámbiale el plan", r.data["detail"])
        self.assertEqual(r.data["limit"], "max_admins")

    def test_dos_empresas_no_pueden_llamarse_igual(self):
        """En la lista del panel no se distinguen, y cada diálogo dice solo el
        nombre: con dos iguales no se sabe a cuál se le está cambiando el plan."""
        self.client.force_authenticate(self.root)
        r = self.client.post(
            f"{ADMIN}/companies/",
            {"name": self.company.name.upper(), "slug": "otra-igual", "country": "CO"},
            format="json",
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn(f"/{self.company.slug}", str(r.data["name"]))

    def test_solo_el_super_admin_da_de_alta_administradores(self):
        self.client.force_authenticate(self.adm)
        r = self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/admins/",
            {"username": "colado"}, format="json",
        )
        self.assertEqual(r.status_code, 403)

    def test_se_le_puede_poner_clave_nueva_al_administrador_que_perdio_la_suya(self):
        self.client.force_authenticate(self.root)
        r = self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/admins/{self.adm.pk}/reset-password/",
            {}, format="json",
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.adm.refresh_from_db()
        self.assertTrue(self.adm.check_password(r.data["temp_password"]))
        self.assertTrue(r.data["must_change_password"])

    def test_no_se_le_cambia_la_clave_a_quien_no_es_administrador_de_esa_empresa(self):
        ajeno = self.make_user("ajeno", RRHH)
        self.client.force_authenticate(self.root)
        r = self.client.post(
            f"{ADMIN}/companies/{self.company.slug}/admins/{ajeno.pk}/reset-password/",
            {}, format="json",
        )
        self.assertEqual(r.status_code, 404, r.data)

    def test_el_resumen_avisa_de_lo_que_vence_y_de_lo_vencido(self):
        from django.utils import timezone

        from tenants.context import tenant_context
        from tenants.testing import make_company

        self.client.force_authenticate(self.root)
        plan = plan_pequeno()
        hoy = timezone.localdate()

        activate(self.company, plan, start_date=hoy, end_date=hoy + dt.timedelta(days=10))
        vencida = make_company("vencida", country="CO")
        with tenant_context(vencida):
            activate(
                vencida, plan,
                start_date=hoy - dt.timedelta(days=60), end_date=hoy - dt.timedelta(days=5),
            )

        resumen = self.client.get(f"{ADMIN}/overview/").data
        por_vencer = [s["company_slug"] for s in resumen["subscriptions"]["expiring_soon"]]
        vencidas = [s["company_slug"] for s in resumen["subscriptions"]["expired"]]
        self.assertIn(self.company.slug, por_vencer)
        self.assertIn("vencida", vencidas)
        self.assertEqual(resumen["companies"]["total"], 2)
