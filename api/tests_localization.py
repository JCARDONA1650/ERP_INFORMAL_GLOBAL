"""Cada empresa trabaja en su país: su moneda, su zona horaria y su idioma.

Lo que se comprueba aquí no es cosmético. El redondeo decide cuánto se paga, y la
zona horaria decide a qué día —y por tanto a qué quincena— pertenece una jornada.
"""
import datetime as dt
from decimal import Decimal

from django.utils import timezone

from accounts.roles import ADMINISTRADOR
from attendance.models import Attendance
from finance.models import ProjectIncome
from payroll.models import PayrollPeriod
from payroll.services import close_period, recalculate_period
from projects.models import Project
from tenants.context import tenant_context
from workers.models import Employee

from .testing import TenantAPITestCase, make_company

# 2 de julio de 2026, 04:30 UTC. En Bogotá son las 23:30 del día 1; en Nueva York,
# las 00:30 del día 2, porque en julio allí rige el horario de verano (UTC-4).
CRUCE = dt.datetime(2026, 7, 2, 4, 30, tzinfo=dt.timezone.utc)


class MonedaPorEmpresaTests(TenantAPITestCase):
    """La moneda sale de la empresa; no hay un dólar por defecto escondido."""

    company_slug = "andinas"
    company_country = "CO"

    def test_la_empresa_colombiana_trabaja_en_pesos(self):
        self.assertEqual(self.company.currency, "COP")
        self.assertEqual(self.company.timezone, "America/Bogota")
        self.assertEqual(self.company.language, "es")

    def test_el_trabajador_hereda_la_moneda_de_su_empresa(self):
        empleado = Employee.objects.create(full_name="Ana Gomez", hourly_rate="12000")
        self.assertEqual(empleado.currency, "COP")

    def test_el_proyecto_hereda_la_moneda_de_su_empresa(self):
        proyecto = Project.objects.create(name="Torre Chapinero", contract_value="2400000000")
        self.assertEqual(proyecto.contract_currency, "COP")

    def test_el_movimiento_de_finanzas_hereda_la_moneda(self):
        proyecto = Project.objects.create(name="Torre Chapinero")
        admin = self.make_user("adm", ADMINISTRADOR)
        ingreso = ProjectIncome.objects.create(
            project=proyecto, date=dt.date(2026, 12, 1), amount="1000000", created_by=admin
        )
        self.assertEqual(ingreso.currency, "COP")

    def test_cada_empresa_con_la_suya_en_la_misma_base(self):
        usa = make_company("ambugroup", country="US")
        propio = Employee.objects.create(full_name="Ana Gomez")
        with tenant_context(usa):
            ajeno = Employee.objects.create(full_name="John Smith")
        self.assertEqual((propio.currency, ajeno.currency), ("COP", "USD"))


class RedondeoEnPesosTests(TenantAPITestCase):
    """El peso colombiano no se parte: una nómina con centavos no cuadra con lo que se paga."""

    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin = cls.make_user("adm", ADMINISTRADOR)
        cls.proyecto = Project.objects.create(name="Torre Chapinero")
        # 12.345,67 por hora: cualquier cálculo arrastra decimales.
        cls.empleado = Employee.objects.create(full_name="Ana Gomez", hourly_rate="12345.67")
        cls.proyecto.employees.add(cls.empleado)

    def _jornada(self, dia, entrada, salida):
        tz = timezone.get_current_timezone()
        return Attendance.objects.create(
            project=self.proyecto,
            employee=self.empleado,
            date=dia,
            check_in=dt.datetime(dia.year, dia.month, dia.day, entrada, tzinfo=tz),
            check_out=dt.datetime(dia.year, dia.month, dia.day, salida, tzinfo=tz),
        )

    def test_la_nomina_en_pesos_no_deja_centavos(self):
        self._jornada(dt.date(2026, 12, 1), 7, 12)
        periodo = PayrollPeriod.objects.create(
            start_date=dt.date(2026, 12, 1), end_date=dt.date(2026, 12, 15), created_by=self.admin
        )
        recalculate_period(periodo, self.admin)
        linea = periodo.lines.get()
        self.assertEqual(linea.currency, "COP")
        self.assertEqual(linea.base_amount, linea.base_amount.to_integral_value())

    def test_el_ajuste_tambien_se_redondea_al_peso(self):
        from payroll.services import set_adjustment

        self._jornada(dt.date(2026, 12, 1), 7, 12)
        periodo = PayrollPeriod.objects.create(
            start_date=dt.date(2026, 12, 1), end_date=dt.date(2026, 12, 15), created_by=self.admin
        )
        recalculate_period(periodo, self.admin)
        linea = set_adjustment(periodo.lines.get(), "1500.49", "bonificación", self.admin)
        self.assertEqual(linea.adjustment, Decimal("1500"))

    def test_el_gasto_que_genera_el_cierre_cuadra_con_la_nomina(self):
        """El reparto entre proyectos nunca debe perder ni inventar un peso."""
        otro = Project.objects.create(name="Vía Soacha")
        otro.employees.add(self.empleado)
        self._jornada(dt.date(2026, 12, 1), 7, 12)
        Attendance.objects.create(
            project=otro,
            employee=self.empleado,
            date=dt.date(2026, 12, 2),
            check_in=dt.datetime(2026, 12, 2, 7, tzinfo=timezone.get_current_timezone()),
            check_out=dt.datetime(2026, 12, 2, 12, tzinfo=timezone.get_current_timezone()),
        )
        periodo = PayrollPeriod.objects.create(
            start_date=dt.date(2026, 12, 1), end_date=dt.date(2026, 12, 15), created_by=self.admin
        )
        recalculate_period(periodo, self.admin)
        total_nomina = sum(line.total for line in periodo.lines.all())

        close_period(periodo, self.admin)
        gastos = periodo.expenses.all()
        self.assertEqual(sum(g.amount for g in gastos), total_nomina)
        for gasto in gastos:
            self.assertEqual(gasto.amount, gasto.amount.to_integral_value())


class ZonaHorariaPorEmpresaTests(TenantAPITestCase):
    """A qué día pertenece una marcación depende de dónde está la obra."""

    company_slug = "andinas"
    company_country = "CO"

    def test_la_misma_hora_cae_en_dias_distintos_segun_el_pais(self):
        usa = make_company("ambugroup", country="US")

        # Dentro de la empresa colombiana (la activa en esta prueba).
        self.assertEqual(timezone.localdate(CRUCE), dt.date(2026, 7, 1))

        with timezone.override(usa.timezone):
            self.assertEqual(timezone.localdate(CRUCE), dt.date(2026, 7, 2))

    def test_una_marcacion_nocturna_en_bogota_no_se_va_al_dia_siguiente(self):
        """Las 23:30 del 1 de julio en Bogotá tienen que quedar en el 1 de julio.

        Sin zona horaria por empresa, la aplicación las habría guardado como día 2
        y la jornada se habría ido a la quincena siguiente.
        """
        self.assertEqual(timezone.get_current_timezone_name(), "America/Bogota")
        local = timezone.localtime(CRUCE)
        self.assertEqual((local.hour, local.minute), (23, 30))
        self.assertEqual(local.date(), dt.date(2026, 7, 1))
