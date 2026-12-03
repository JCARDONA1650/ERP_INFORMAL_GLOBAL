"""La campana de avisos: cada quien ve los suyos, de todas sus empresas."""
from accounts.roles import ADMINISTRADOR, RRHH
from notifications.models import KIND_PLAN_EXPIRING
from notifications.services import notify
from tenants.context import tenant_context
from tenants.testing import make_company

from .testing import TenantAPITestCase

LISTA = "/api/notifications/"
LEER = "/api/notifications/read/"


class AvisosApiTests(TenantAPITestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.ana = cls.make_user("ana", ADMINISTRADOR)
        cls.beto = cls.make_user("beto", RRHH)
        cls.otra = make_company("otra", country="CO")
        with tenant_context(cls.otra):
            cls.ana_otra = cls.make_user("ana-otra", ADMINISTRADOR, company=cls.otra)

    def crear(self, user, clave, company=None, titulo="Tu plan vence pronto"):
        return notify(
            user, kind=KIND_PLAN_EXPIRING, title=titulo, body="Cuerpo del aviso",
            dedupe_key=clave, company=company or self.company,
        )

    def test_sin_sesion_no_hay_avisos(self):
        self.assertEqual(self.client.get(LISTA).status_code, 401)

    def test_cada_quien_ve_los_suyos(self):
        self.crear(self.ana, "a")
        self.crear(self.beto, "b", titulo="Otro aviso")

        self.client.force_authenticate(self.ana)
        r = self.client.get(LISTA)
        self.assertEqual(r.status_code, 200)
        self.assertEqual([a["title"] for a in r.data["results"]], ["Tu plan vence pronto"])
        self.assertEqual(r.data["unread"], 1)

    def test_los_avisos_no_dependen_de_la_empresa_en_la_que_estes(self):
        """Una persona en dos empresas ve los avisos de ambas de una sola vez."""
        self.crear(self.ana, "a", titulo="Aviso de demo")
        self.crear(self.ana, "b", company=self.otra, titulo="Aviso de otra")

        self.client.force_authenticate(self.ana)
        r = self.client.get(LISTA)
        self.assertEqual(r.data["unread"], 2)
        self.assertEqual(
            {a["company"] for a in r.data["results"]}, {self.company.slug, self.otra.slug}
        )

    def test_se_pueden_pedir_solo_los_no_leidos(self):
        primero = self.crear(self.ana, "a")
        self.crear(self.ana, "b", titulo="Aviso nuevo")
        self.client.force_authenticate(self.ana)
        self.client.post(LEER, {"ids": [primero.pk]}, format="json")

        r = self.client.get(f"{LISTA}?unread=true")
        self.assertEqual([a["title"] for a in r.data["results"]], ["Aviso nuevo"])
        self.assertEqual(r.data["unread"], 1)

    def test_marcar_todos_como_leidos(self):
        self.crear(self.ana, "a")
        self.crear(self.ana, "b", titulo="Aviso nuevo")
        self.client.force_authenticate(self.ana)

        r = self.client.post(LEER, {}, format="json")
        self.assertEqual(r.data["marked"], 2)
        self.assertEqual(self.client.get(LISTA).data["unread"], 0)

    def test_no_se_pueden_marcar_los_de_otra_persona(self):
        ajeno = self.crear(self.beto, "a")
        self.client.force_authenticate(self.ana)
        r = self.client.post(LEER, {"ids": [ajeno.pk]}, format="json")
        self.assertEqual(r.data["marked"], 0)
        ajeno.refresh_from_db()
        self.assertIsNone(ajeno.read_at)

    def test_ids_mal_formados_son_400(self):
        self.client.force_authenticate(self.ana)
        self.assertEqual(self.client.post(LEER, {"ids": "todos"}, format="json").status_code, 400)

    def test_los_avisos_siguen_llegando_con_el_plan_vencido(self):
        """La campana no puede quedarse muda justo cuando hay que avisar del bloqueo."""
        import datetime as dt

        from billing.models import Plan
        from billing.services import activate
        from django.utils import timezone

        plan = Plan.objects.create(code="simple", name="Simple")
        hoy = timezone.localdate()
        activate(
            self.company, plan,
            start_date=hoy - dt.timedelta(days=60), end_date=hoy - dt.timedelta(days=1),
        )
        self.crear(self.ana, "a")

        self.client.force_authenticate(self.ana)
        # La API de la empresa está bloqueada…
        self.assertEqual(self.client.get(self.url("projects/")).status_code, 402)
        # …pero los avisos, que no son de una empresa, siguen llegando.
        self.assertEqual(self.client.get(LISTA).status_code, 200)
