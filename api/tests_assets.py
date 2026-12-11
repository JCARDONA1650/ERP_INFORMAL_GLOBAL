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
def hoy() -> dt.date:
    """El día de la empresa, preguntado cuando hace falta.

    Como constante de módulo se calcularía al importar, cuando todavía no hay
    zona horaria activada: a la una de la mañana en UTC, en Bogotá es ayer.
    """
    return timezone.localdate()


def vence_en(dias: int) -> str:
    return (hoy() + dt.timedelta(days=dias)).isoformat()


class EquiposBase(TenantAPITestCase):
    """Las dos máquinas y los cuatro usuarios que usan todas las pruebas."""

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
            bought_on=hoy(), created_by=cls.adm,
        )
        cls.ajena = Asset.objects.create(
            name="Vibrocompactador", project=cls.otra_obra, created_by=cls.adm
        )

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def eventos(self, maquina=None):
        return self.url(f"{EQUIPOS}{(maquina or self.maquina).pk}/events/")


class EquiposApiTests(EquiposBase):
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

    def test_un_numero_entero_se_guarda_entero(self):
        """Un 10 escrito a mano volvía al formulario como «10.0».

        `float` siempre deja la parte decimal, y la depreciación del 10 % se
        leía como si alguien hubiera tecleado un decimal que no escribió. La
        coma se sigue aceptando: es como se escribe aquí.
        """
        r = self.client.patch(
            self.url(f"{EQUIPOS}{self.maquina.pk}/"),
            {"country_data": {"depreciacion_anual_pct": "10", "iva_pagado": "7,5"}},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["country_data"]["depreciacion_anual_pct"], "10")
        self.assertEqual(r.data["country_data"]["iva_pagado"], "7.5")

    def test_un_dato_de_otro_pais_no_se_cuela(self):
        r = self.client.patch(
            self.url(f"{EQUIPOS}{self.maquina.pk}/"),
            {"country_data": {"dr405_county": "Miami-Dade"}},
            format="json",
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("country_data", r.data)

    # ── eventos ──

    def test_el_soat_no_se_ofrece_fuera_de_colombia(self):
        """No es un texto sin traducir: en Estados Unidos ese trámite no
        existe, y quien lo eligiera apuntaría su póliza donde nadie la busca."""
        tipos = {t["value"] for t in self.client.get(self.url(f"{EQUIPOS}schema/")).data["event_types"]}
        esperado = "soat" in tipos
        self.assertEqual(esperado, self.company.country == "CO", tipos)
        # Los que valen en todas partes siguen estando.
        self.assertIn("maintenance", tipos)
        self.assertIn("hourmeter", tipos)

    def test_un_evento_vacio_no_se_guarda(self):
        """«Mantenimiento · — · — · — · —» no dice qué pasó, y la historia de
        la máquina es lo que después se mira para decidir si se repara."""
        r = self.client.post(
            self.eventos(), {"type": EVENT_MAINTENANCE, "date": "2026-12-10"}, format="json"
        )
        self.assertEqual(r.status_code, 400, r.data)
        self.assertIn("al menos el detalle", str(r.data))

    def test_cada_tipo_pide_lo_suyo(self):
        sin_lectura = self.client.post(
            self.eventos(), {"type": EVENT_HOURMETER, "date": "2026-12-10"}, format="json"
        )
        self.assertEqual(sin_lectura.status_code, 400)
        self.assertIn("lectura del horómetro", str(sin_lectura.data))

        con_detalle = self.client.post(
            self.eventos(),
            {"type": EVENT_MAINTENANCE, "date": "2026-12-10", "notes": "Cambio de aceite"},
            format="json",
        )
        self.assertEqual(con_detalle.status_code, 201, con_detalle.data)

    def test_un_evento_mal_apuntado_se_puede_quitar_con_su_gasto(self):
        creado = self.client.post(
            self.eventos(),
            {"type": EVENT_INSTALMENT, "date": "2027-01-15", "cost": "8500000"},
            format="json",
        )
        self.assertEqual(creado.status_code, 201, creado.data)
        self.assertEqual(ProjectExpense.objects.count(), 1)

        borrado = self.client.delete(
            self.url(f"{EQUIPOS}{self.maquina.pk}/events/{creado.data['id']}/")
        )
        self.assertEqual(borrado.status_code, 204, getattr(borrado, "data", None))
        # El gasto se va con él: no se queda uno sin el otro.
        self.assertEqual(ProjectExpense.objects.count(), 0)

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
            {"type": EVENT_SOAT, "date": hoy().isoformat(), "due_on": vence_en(15)},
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
            {"type": EVENT_SOAT, "date": hoy().isoformat(), "due_on": vence_en(15)},
            format="json",
        )
        self.client.force_authenticate(self.sup)
        self.assertEqual(self.client.get(self.url(f"{EQUIPOS}alerts/")).data, [])

    def test_de_una_maquina_dada_de_baja_no_se_avisa(self):
        self.client.post(
            self.eventos(),
            {"type": EVENT_SOAT, "date": hoy().isoformat(), "due_on": vence_en(15)},
            format="json",
        )
        self.client.patch(
            self.url(f"{EQUIPOS}{self.maquina.pk}/"), {"status": STATUS_RETIRED}, format="json"
        )
        self.assertEqual(self.client.get(self.url(f"{EQUIPOS}alerts/")).data, [])


class ProximoVencimientoTests(EquiposBase):
    """Lo que la ficha llama «próximo vencimiento»."""

    def anotar(self, tipo, vence):
        return self.client.post(
            self.eventos(),
            {"type": tipo, "date": hoy().isoformat(), "due_on": vence.isoformat()},
            format="json",
        )

    def ficha(self):
        return self.client.get(self.url(f"{EQUIPOS}{self.maquina.pk}/")).data

    def test_renovar_el_soat_cambia_el_proximo_vencimiento(self):
        """Antes se tomaba el `due_on` menor: el SOAT ya renovado seguía
        saliendo como el próximo vencimiento hasta que pasara su fecha."""
        self.anotar(EVENT_SOAT, hoy() + dt.timedelta(days=15))
        self.anotar(EVENT_SOAT, hoy() + dt.timedelta(days=380))
        self.assertEqual(self.ficha()["next_due"]["days_left"], 380)

    def test_entre_dos_tipos_manda_el_mas_cercano(self):
        self.anotar(EVENT_SOAT, hoy() + dt.timedelta(days=380))
        self.anotar(EVENT_MAINTENANCE, hoy() + dt.timedelta(days=5))
        proximo = self.ficha()["next_due"]
        self.assertEqual(proximo["type"], EVENT_MAINTENANCE)
        self.assertEqual(proximo["days_left"], 5)

    def test_sin_nada_que_venza_no_hay_proximo(self):
        self.assertIsNone(self.ficha()["next_due"])


class HistoriaDelSupervisorTests(EquiposBase):
    """Lo que la máquina hace, no lo que cuesta."""

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)
        for tipo, datos in (
            (EVENT_INSTALMENT, {"cost": "8500000"}),
            (EVENT_MAINTENANCE, {"cost": "450000", "notes": "Cambio de aceite"}),
        ):
            self.client.post(
                self.eventos(), {"type": tipo, "date": hoy().isoformat(), **datos}, format="json"
            )

    def test_el_administrador_ve_las_cuotas(self):
        tipos = [e["type"] for e in self.client.get(self.eventos()).data]
        self.assertIn(EVENT_INSTALMENT, tipos)

    def test_el_supervisor_no_ve_ni_que_hay_cuotas(self):
        """Sin importe, una cuota sigue diciendo que hay un crédito."""
        self.client.force_authenticate(self.sup)
        eventos = self.client.get(self.eventos()).data
        self.assertEqual([e["type"] for e in eventos], [EVENT_MAINTENANCE])

    def test_el_supervisor_tampoco_ve_el_gasto_que_dejó(self):
        self.client.force_authenticate(self.sup)
        evento = self.client.get(self.eventos()).data[0]
        self.assertNotIn("cost", evento)
        self.assertNotIn("expense_id", evento)

    def test_el_esquema_dice_cuáles_son_los_financieros(self):
        r = self.client.get(self.url(f"{EQUIPOS}schema/"))
        self.assertEqual(r.data["financial_event_types"], [EVENT_INSTALMENT])


class EquiposEnEstadosUnidosTests(TenantAPITestCase):
    """Lo que cambia de país no es solo el idioma."""

    company_slug = "ambugroup"
    company_country = "US"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR)

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.adm)

    def test_no_se_ofrece_el_soat(self):
        tipos = {
            t["value"]
            for t in self.client.get(self.url(f"{EQUIPOS}schema/")).data["event_types"]
        }
        self.assertNotIn("soat", tipos)
        self.assertIn("maintenance", tipos)

    def test_y_tampoco_se_puede_mandar_por_la_api(self):
        maquina = Asset.objects.create(name="Backhoe loader", created_by=self.adm)
        r = self.client.post(
            self.url(f"{EQUIPOS}{maquina.pk}/events/"),
            {"type": "soat", "date": "2026-12-10", "due_on": "2027-12-10"},
            format="json",
        )
        self.assertEqual(r.status_code, 400, r.data)
