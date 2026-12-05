"""El comando que crea las dos empresas de demostración.

Lo que más importa aquí no es que cree bien los datos, sino que **no pueda
correr en producción**: sus contraseñas están en el repositorio.
"""
import datetime as dt

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from billing.services import current_subscription
from payroll.models import PayrollPeriod
from projects.models import Project
from tenants.context import tenant_context
from tenants.models import Company
from workers.models import Employee


class SeguridadDelComandoTests(TestCase):
    def test_con_debug_apagado_se_niega(self):
        # Las pruebas ya corren con DEBUG=False: es el caso de producción.
        with self.assertRaises(CommandError) as fallo:
            call_command("seed_demo", verbosity=0)
        self.assertIn("desarrollo", str(fallo.exception))
        self.assertEqual(Company.objects.count(), 0)


@override_settings(DEBUG=True)
class DatosDeDemostracionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        call_command("seed_demo", verbosity=0)

    def test_crea_las_dos_empresas_con_lo_suyo(self):
        ambu = Company.objects.get(slug="ambugroup")
        andinas = Company.objects.get(slug="construandinas")
        self.assertEqual((ambu.country, ambu.currency, ambu.language), ("US", "USD", "en"))
        self.assertEqual(ambu.timezone, "America/New_York")
        self.assertEqual((andinas.country, andinas.currency), ("CO", "COP"))
        self.assertEqual(andinas.timezone, "America/Bogota")

    def test_cada_empresa_trae_sus_obras_y_su_gente(self):
        for slug, obras, gente in (("ambugroup", 3, 10), ("construandinas", 3, 12)):
            with self.subTest(slug=slug), tenant_context(Company.objects.get(slug=slug)):
                self.assertEqual(Project.objects.count(), obras)
                self.assertEqual(Employee.objects.count(), gente)

    def test_la_demo_entra_directo_sin_cambiar_la_contrasena(self):
        from django.contrib.auth import get_user_model

        usuario = get_user_model().objects.get(username="co.admin")
        self.assertTrue(usuario.check_password("Andinas.Demo-2026"))
        self.assertFalse(usuario.profile.must_change_password)

    def test_la_suscripcion_colombiana_vence_pronto_a_proposito(self):
        suscripcion = current_subscription(Company.objects.get(slug="construandinas"))
        self.assertEqual(str(suscripcion.end_date), "2026-12-31")
        self.assertEqual(suscripcion.grace_days, 3)

    def test_deja_las_nominas_de_los_dos_modos_liquidadas(self):
        with tenant_context(Company.objects.get(slug="construandinas")):
            modos = set(PayrollPeriod.objects.values_list("regime", flat=True))
            self.assertEqual(modos, {"informal", "co_formal", "co_prima"})
            formal = PayrollPeriod.objects.get(regime="co_formal")
            self.assertTrue(formal.lines.exists())

    def test_la_semana_de_estados_unidos_paga_horas_extra(self):
        with tenant_context(Company.objects.get(slug="ambugroup")):
            periodo = PayrollPeriod.objects.get(regime="us_hourly")
            linea = periodo.lines.get(employee__document_id="US-002")
            partidas = {c.concept.code: c for c in linea.concepts.all()}
            self.assertEqual(partidas["regular_hours"].quantity, 40)
            self.assertEqual(partidas["overtime_hours"].quantity, 5)

    def test_se_puede_volver_a_correr_sin_duplicar_nada(self):
        call_command("seed_demo", verbosity=0)
        self.assertEqual(Company.objects.filter(slug="construandinas").count(), 1)
        with tenant_context(Company.objects.get(slug="construandinas")):
            self.assertEqual(Employee.objects.count(), 12)
            self.assertEqual(PayrollPeriod.objects.count(), 3)

    def test_deja_una_nomina_cerrada_para_que_finanzas_no_este_vacia(self):
        from finance.models import ProjectExpense

        with tenant_context(Company.objects.get(slug="construandinas")):
            cerrada = PayrollPeriod.objects.get(regime="co_formal")
            self.assertFalse(cerrada.is_open)
            gasto = ProjectExpense.objects.filter(payroll_period=cerrada).first()
            self.assertIsNotNone(gasto)

    def test_carga_el_cambio_legal_de_mitad_de_año(self):
        """La jornada y el recargo dominical cambian en julio, no en enero."""
        from legal.services import parameters_for

        empresa = Company.objects.get(slug="construandinas")
        enero = parameters_for("CO", dt.date(2026, 3, 1), empresa)
        diciembre = parameters_for("CO", dt.date(2026, 12, 15), empresa)
        self.assertEqual(enero["jornada_semanal_horas"], "48")
        self.assertEqual(diciembre["jornada_semanal_horas"], "42")
        self.assertEqual(diciembre["recargos"]["dominical_festivo"], "90")
        # Lo de enero no se pierde al crear el juego de julio.
        self.assertEqual(diciembre["smmlv"], enero["smmlv"])

    def test_reset_deja_la_base_como_recien_sembrada(self):
        """Después de una revisión quedan empresas y obras de prueba: --reset
        las borra y vuelve a crear solo la demostración."""
        otra = Company.objects.create(name="QA Prueba", slug="qa-prueba", country="CO")
        with tenant_context(otra):
            Project.objects.create(name="Obra de prueba")

        call_command("seed_demo", "--reset", verbosity=0)

        self.assertFalse(Company.objects.filter(slug="qa-prueba").exists())
        self.assertEqual(
            set(Company.objects.values_list("slug", flat=True)),
            {"ambugroup", "construandinas"},
        )

    def test_la_demostracion_tambien_compra(self):
        from purchases.models import Purchase, Supplier

        with tenant_context(Company.objects.get(slug="construandinas")):
            self.assertEqual(Supplier.objects.count(), 3)
            compras = Purchase.objects.all()
            self.assertEqual(compras.count(), 4)
            # Cada compra dejó su gasto en Finanzas, y solo uno.
            self.assertTrue(all(c.expense_id for c in compras))
            self.assertEqual(
                compras.get(doc_number="FE-0912").total, compras.get(doc_number="FE-0912").expense.amount
            )
