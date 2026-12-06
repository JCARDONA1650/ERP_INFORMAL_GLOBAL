"""Equipos desde la API: quién ve la máquina y quién ve lo que costó."""
import datetime as dt
from decimal import Decimal

from django.utils import timezone

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from finance.models import ProjectExpense
from projects.models import Project
from purchases.assets import (
    EVENT_HOURMETER,
    EVENT_INSTALMENT,
    EVENT_MAINTENANCE,
    EVENT_SOAT,
    STATUS_RETIRED,
    Asset,
)

from .testing import TenantAPITestCase

EQUIPOS = "assets/"
# El reloj: el aviso cuenta los días que faltan contra hoy.
HOY = timezone.localdate()
VENCE_EN_15 = (HOY + dt.timedelta(days=15)).isoformat()


class EquiposApiTests(TenantAPITestCase):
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
        cls.otra_obra = Project.objects.create(name="Vía Soacha")
        cls.otra_obra.supervisors.add(cls.ajeno)

        cls.maquina = Asset.objects.create(
            name="Retroexcavadora", brand="Caterpillar", model="420F",
            serial="CAT420F-0099", project=cls.obra, cost=Decimal("320000000"),
            bought_on=HOY, created_by=cls.adm,
        )
        cls.ajena = Asset.objects.create(
            name="Vibrocompactador", project=cls.otra_obra, created_by=cls.adm
        )

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def eventos(self, maquina=None):
        return self.url(f"{EQUIPOS}{(maquina or self.maquina).pk}/events/")

    # ── quién entra ──

    def test_el_administrador_ve_todas_las_maquinas(self):
        r = self.client.get(self.url(EQUIPOS))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["results"]), 2)

    def test_el_supervisor_solo_ve_las_de_su_obra(self):
        self.client.force_authenticate(self.sup)
        r = self.client.get(self.url(EQUIPOS))
        self.assertEqual([m["name"] for m in r.data["results"]], ["Retroexcavadora"])

    def test_rrhh_no_entra_a_equipos(self):
        """Las máquinas no son su trabajo."""
        self.client.force_authenticate(self.hr)
        self.assertEqual(self.client.get(self.url(EQUIPOS)).status_code, 403)

    def test_el_supervisor_no_ve_lo_que_costo(self):
        self.client.force_authenticate(self.sup)
        ficha = self.client.get(self.url(f"{EQUIPOS}{self.maquina.pk}/")).data
        self.assertNotIn("cost", ficha)
        self.assertEqual(ficha["hourmeter"], 0)

    def test_el_administrador_si_ve_lo_que_costo(self):
        ficha = self.client.get(self.url(f"{EQUIPOS}{self.maquina.pk}/")).data
        self.assertEqual(ficha["cost"], "320000000.00")
        self.assertEqual(ficha["currency"], "COP")

    def test_el_supervisor_no_crea_fichas(self):
        self.client.force_authenticate(self.sup)
        r = self.client.post(
            self.url(EQUIPOS), {"name": "Minicargador", "project": self.obra.pk}, format="json"
        )
        self.assertEqual(r.status_code, 403)

    def test_la_maquina_de_otra_obra_no_se_abre(self):
        self.client.force_authenticate(self.sup)
        self.assertEqual(
            self.client.get(self.url(f"{EQUIPOS}{self.ajena.pk}/")).status_code, 404
        )

    # ── la ficha ──

    def test_el_administrador_crea_una_ficha(self):
        r = self.client.post(
            self.url(EQUIPOS),
            {"name": "Minicargador", "brand": "Bobcat", "serial": "s650-77",
             "project": self.obra.pk, "cost": "95000000", "bought_on": "2026-12-05"},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["serial"], "S650-77")
        self.assertEqual(r.data["acquisition"], "cash")
        self.assertTrue(r.data["is_owned"])

    def test_dos_maquinas_no_comparten_serial(self):
        r = self.client.post(
            self.url(EQUIPOS),
            {"name": "Otra", "serial": "cat420f-0099", "project": self.obra.pk},
            format="json",
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("serial", r.data)

    # ── los datos del país ──

    def test_el_esquema_es_el_del_pais_de_la_empresa(self):
        r = self.client.get(self.url(f"{EQUIPOS}schema/"))
        self.assertEqual(r.data["country"], "CO")
        claves = {c["key"] for c in r.data["schema"]}
        self.assertIn("runt_codigo", claves)
        self.assertNotIn("dr405_county", claves)
        self.assertIn("Registro", r.data["groups"])

    def test_se_guardan_los_datos_del_pais(self):
        r = self.client.patch(
            self.url(f"{EQUIPOS}{self.maquina.pk}/"),
            {"country_data": {"placa": "SKT123", "soat_aseguradora": "Sura"}},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["country_data"]["placa"], "SKT123")

    def test_un_dato_de_otro_pais_no_se_cuela(self):
        r = self.client.patch(
            self.url(f"{EQUIPOS}{self.maquina.pk}/"),
            {"country_data": {"dr405_county": "Miami-Dade"}},
            format="json",
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("country_data", r.data)

    # ── eventos ──

    def test_una_cuota_deja_su_gasto_en_finanzas(self):
        r = self.client.post(
            self.eventos(),
            {"type": EVENT_INSTALMENT, "date": "2027-01-15", "cost": "8500000"},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        gasto = ProjectExpense.objects.get()
        self.assertEqual(gasto.amount, Decimal("8500000"))
        self.assertEqual(str(gasto.date), "2027-01-15")

    def test_el_supervisor_apunta_el_horometro(self):
        self.client.force_authenticate(self.sup)
        r = self.client.post(
            self.eventos(), {"type": EVENT_HOURMETER, "date": "2026-12-05", "hourmeter": 1200},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.maquina.refresh_from_db()
        self.assertEqual(self.maquina.hourmeter, 1200)

    def test_el_supervisor_no_apunta_una_cuota(self):
        self.client.force_authenticate(self.sup)
        r = self.client.post(
            self.eventos(), {"type": EVENT_INSTALMENT, "date": "2026-12-05", "cost": "8500000"},
            format="json",
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("type", r.data)

    def test_un_importe_del_supervisor_no_se_guarda(self):
        """Aunque entre por la API y no por la pantalla: no ve dinero."""
        self.client.force_authenticate(self.sup)
        r = self.client.post(
            self.eventos(),
            {"type": EVENT_MAINTENANCE, "date": "2026-12-05", "cost": "450000",
             "notes": "Cambio de aceite"},
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(ProjectExpense.objects.count(), 0)
        self.assertNotIn("cost", r.data)

    def test_la_historia_de_la_maquina_se_lee_entera(self):
        self.client.post(
            self.eventos(), {"type": EVENT_MAINTENANCE, "date": "2026-12-05",
                             "cost": "450000"}, format="json",
        )
        self.client.post(
            self.eventos(), {"type": EVENT_HOURMETER, "date": "2026-12-06",
                             "hourmeter": 1300}, format="json",
        )
        r = self.client.get(self.eventos())
        self.assertEqual(len(r.data), 2)
        self.assertEqual(r.data[0]["type"], EVENT_HOURMETER)  # el más reciente primero

    # ── avisos ──

    def test_avisa_de_lo_que_vence_pronto(self):
        self.client.post(
            self.eventos(),
            {"type": EVENT_SOAT, "date": HOY.isoformat(), "due_on": VENCE_EN_15},
            format="json",
        )
        r = self.client.get(self.url(f"{EQUIPOS}alerts/"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data), 1)
        self.assertEqual(r.data[0]["type"], EVENT_SOAT)
        self.assertEqual(r.data[0]["days_left"], 15)

    def test_el_supervisor_solo_recibe_los_avisos_de_su_obra(self):
        self.client.post(
            self.url(f"{EQUIPOS}{self.ajena.pk}/events/"),
            {"type": EVENT_SOAT, "date": HOY.isoformat(), "due_on": VENCE_EN_15},
            format="json",
        )
        self.client.force_authenticate(self.sup)
        self.assertEqual(self.client.get(self.url(f"{EQUIPOS}alerts/")).data, [])

    def test_de_una_maquina_dada_de_baja_no_se_avisa(self):
        self.client.post(
            self.eventos(),
            {"type": EVENT_SOAT, "date": HOY.isoformat(), "due_on": VENCE_EN_15},
            format="json",
        )
        self.client.patch(
            self.url(f"{EQUIPOS}{self.maquina.pk}/"), {"status": STATUS_RETIRED}, format="json"
        )
        self.assertEqual(self.client.get(self.url(f"{EQUIPOS}alerts/")).data, [])
