"""Avisos de vencimiento: a quién, cuándo y una sola vez."""
import datetime as dt

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from io import StringIO

from accounts.roles import ADMINISTRADOR, RRHH, SUPERVISOR
from billing.models import STATUS_CANCELLED, Plan
from billing.services import activate, suspend
from tenants.context import tenant_context
from tenants.testing import TenantTestCase, make_company

from .expirations import HITOS, destinatarios, pending_for, run
from .models import KIND_PLAN_EXPIRED, KIND_PLAN_EXPIRING, LEVEL_CRITICAL, Notification
from .services import mark_read, notify, unread_for

HOY = dt.date(2026, 12, 15)
CORREO_EN_MEMORIA = override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
)


def plan_simple() -> Plan:
    return Plan.objects.create(code="simple", name="Simple")


class DestinatariosTests(TenantTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adm = cls.make_user("adm", ADMINISTRADOR, email="adm@empresa.test")
        cls.hr = cls.make_user("hr", RRHH)
        cls.sup = cls.make_user("sup", SUPERVISOR)
        cls.root = get_user_model().objects.create_superuser("root", password="x")

    def test_avisa_al_administrador_de_la_empresa_y_a_la_plataforma(self):
        gente = destinatarios(self.company)
        self.assertIn(self.adm, gente)
        self.assertIn(self.root, gente)

    def test_no_avisa_a_quien_no_decide_sobre_el_plan(self):
        gente = destinatarios(self.company)
        self.assertNotIn(self.hr, gente)
        self.assertNotIn(self.sup, gente)

    def test_el_administrador_de_otra_empresa_no_recibe_nada(self):
        otra = make_company("otra", country="CO")
        with tenant_context(otra):
            ajeno = self.make_user("adm-otra", ADMINISTRADOR, company=otra)
        self.assertNotIn(ajeno, destinatarios(self.company))

    def test_un_administrador_suspendido_deja_de_recibir(self):
        from tenants.models import Membership

        Membership.objects.filter(user=self.adm, company=self.company).update(active=False)
        self.assertNotIn(self.adm, destinatarios(self.company))

    def test_cada_persona_aparece_una_sola_vez(self):
        """El Super Admin que además es Administrador de la empresa no se duplica."""
        from accounts.roles import assign_role

        assign_role(self.root, ADMINISTRADOR, company=self.company)
        gente = destinatarios(self.company)
        self.assertEqual(len(gente), len(set(gente)))


class HitosTests(TenantTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.plan = plan_simple()

    def suscribir(self, vence, gracia=0):
        return activate(
            self.company, self.plan,
            start_date=HOY - dt.timedelta(days=60), end_date=vence, grace_days=gracia,
        )

    def test_avisa_en_cada_hito(self):
        for dias in HITOS:
            with self.subTest(dias=dias):
                s = self.suscribir(HOY + dt.timedelta(days=dias))
                pendiente = pending_for(s, HOY)
                self.assertIsNotNone(pendiente, dias)
                hito, kind, _nivel, titulo, _cuerpo = pendiente
                self.assertEqual(hito, f"D-{dias}")
                self.assertEqual(kind, KIND_PLAN_EXPIRING)
                self.assertIn("vence", titulo)

    def test_en_un_dia_cualquiera_no_molesta(self):
        s = self.suscribir(HOY + dt.timedelta(days=20))
        self.assertIsNone(pending_for(s, HOY))

    def test_el_aviso_sube_de_tono_al_acercarse(self):
        niveles = {}
        for dias in (30, 15, 7, 3, 1):
            niveles[dias] = pending_for(self.suscribir(HOY + dt.timedelta(days=dias)), HOY)[2]
        self.assertEqual(niveles[30], "info")
        self.assertEqual(niveles[15], "info")
        # De una semana para abajo ya hay que hacer algo.
        self.assertEqual(niveles[7], "warning")
        self.assertEqual(niveles[3], "warning")
        self.assertEqual(niveles[1], "warning")

    def test_el_dia_del_vencimiento_es_urgente(self):
        hoy_mismo = pending_for(self.suscribir(HOY), HOY)
        self.assertEqual(hoy_mismo[2], LEVEL_CRITICAL)

    def test_avisa_una_vez_cuando_el_acceso_ya_quedo_cerrado(self):
        s = self.suscribir(HOY - dt.timedelta(days=1))
        pendiente = pending_for(s, HOY)
        self.assertIsNotNone(pendiente)
        hito, kind, nivel, titulo, cuerpo = pendiente
        self.assertEqual((hito, kind, nivel), ("bloqueado", KIND_PLAN_EXPIRED, LEVEL_CRITICAL))
        self.assertIn("bloqueado", titulo)
        self.assertIn("intactos", cuerpo)

    def test_con_gracia_el_aviso_de_bloqueo_llega_mas_tarde(self):
        s = self.suscribir(HOY - dt.timedelta(days=1), gracia=3)
        self.assertIsNone(pending_for(s, HOY))  # todavía en gracia
        self.assertIsNotNone(pending_for(s, HOY + dt.timedelta(days=3)))

    def test_una_suscripcion_cancelada_no_avisa(self):
        s = self.suscribir(HOY + dt.timedelta(days=7))
        s.status = STATUS_CANCELLED
        s.save()
        self.assertIsNone(pending_for(s, HOY))

    def test_una_suspendida_si_sigue_avisando(self):
        """Suspender no es cancelar: el plan sigue venciendo y hay que avisarlo."""
        s = self.suscribir(HOY + dt.timedelta(days=7))
        suspend(s, None)
        s.refresh_from_db()
        self.assertIsNotNone(pending_for(s, HOY))


@CORREO_EN_MEMORIA
class EjecucionTests(TenantTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.plan = plan_simple()
        cls.adm = cls.make_user("adm", ADMINISTRADOR, email="adm@empresa.test")
        cls.root = get_user_model().objects.create_superuser(
            "root", password="x", email="root@plataforma.test"
        )
        cls.suscripcion = activate(
            cls.company, cls.plan,
            start_date=HOY - dt.timedelta(days=60), end_date=HOY + dt.timedelta(days=7),
        )

    def setUp(self):
        super().setUp()
        mail.outbox = []

    def test_crea_el_aviso_y_manda_el_correo(self):
        resultado = run(HOY)
        self.assertEqual(resultado["created"], 2)  # administrador + plataforma
        self.assertEqual(resultado["emailed"], 2)
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("vence en 7 días", mail.outbox[0].subject)

    def test_correrlo_dos_veces_el_mismo_dia_no_duplica(self):
        run(HOY)
        segundo = run(HOY)
        self.assertEqual(segundo["created"], 0)
        self.assertEqual(Notification.objects.count(), 2)

    def test_cada_hito_avisa_por_separado(self):
        run(HOY)  # D-7
        run(HOY + dt.timedelta(days=4))  # D-3
        claves = set(Notification.objects.values_list("dedupe_key", flat=True))
        self.assertEqual(len(claves), 2)
        self.assertEqual(Notification.objects.count(), 4)

    def test_sin_correo_el_aviso_igual_queda_guardado(self):
        """Si el servidor de correo falla, la persona lo ve igual en la aplicación."""
        self.adm.email = ""
        self.adm.save(update_fields=["email"])
        resultado = run(HOY)
        self.assertEqual(resultado["created"], 2)
        self.assertEqual(resultado["emailed"], 1)  # solo la plataforma tiene correo
        self.assertEqual(Notification.objects.filter(user=self.adm).count(), 1)

    def test_el_comando_funciona_y_puede_simular(self):
        salida = StringIO()
        call_command("notify_expirations", "--date", HOY.isoformat(), "--dry-run", stdout=salida)
        self.assertIn("1 suscripción(es) avisarían hoy", salida.getvalue())
        self.assertEqual(Notification.objects.count(), 0)  # la simulación no crea nada

        call_command("notify_expirations", "--date", HOY.isoformat(), "--no-email", stdout=salida)
        self.assertEqual(Notification.objects.count(), 2)
        self.assertEqual(len(mail.outbox), 0)


class AvisosDeLaPersonaTests(TenantTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.ana = cls.make_user("ana", ADMINISTRADOR)
        cls.beto = cls.make_user("beto", RRHH)

    def crear(self, user, clave):
        return notify(
            user, kind=KIND_PLAN_EXPIRING, title="Aviso", body="Cuerpo",
            dedupe_key=clave, company=self.company,
        )

    def test_el_mismo_hecho_no_se_repite(self):
        self.assertIsNotNone(self.crear(self.ana, "x"))
        self.assertIsNone(self.crear(self.ana, "x"))

    def test_el_mismo_hecho_llega_a_cada_persona(self):
        self.crear(self.ana, "x")
        self.assertIsNotNone(self.crear(self.beto, "x"))

    def test_marcar_leidos(self):
        self.crear(self.ana, "a")
        self.crear(self.ana, "b")
        self.assertEqual(unread_for(self.ana).count(), 2)
        self.assertEqual(mark_read(self.ana), 2)
        self.assertEqual(unread_for(self.ana).count(), 0)

    def test_marcar_leido_no_toca_los_de_otra_persona(self):
        self.crear(self.ana, "a")
        self.crear(self.beto, "a")
        mark_read(self.ana)
        self.assertEqual(unread_for(self.beto).count(), 1)

    def test_a_un_usuario_inactivo_no_se_le_avisa(self):
        self.beto.is_active = False
        self.beto.save(update_fields=["is_active"])
        self.assertIsNone(self.crear(self.beto, "z"))
