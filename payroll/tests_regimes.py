"""Modos de liquidación: el informal no cambia y el de Estados Unidos paga extras.

Las cifras de estas pruebas están escritas a mano a propósito: si el motor cambia
y el resultado se mueve, tiene que saltar aquí y no en la quincena de alguien.
"""
import datetime as dt
from decimal import Decimal

from django.utils import timezone

from attendance.models import Attendance
from legal.models import LegalParameterSet
from projects.models import Project
from tenants.testing import TenantTestCase
from workers.models import PAY_DAILY, Employee
from workers.services import set_rate

from .models import REGIME_INFORMAL, REGIME_US_HOURLY, PayrollPeriod
from .regimes import UnknownRegime, get_regime
from .regimes.usa import week_start
from .services import recalculate_period

# Lunes 7 de diciembre de 2026 (comprobado abajo) y la semana que empieza ahí.
LUNES = dt.date(2026, 12, 7)

PARAMETROS_US = {
    "overtime": {"weekly_threshold_hours": "40", "multiplier": "1.5", "workweek_starts_on": 0},
    "minimum_wage": {"federal": "7.25", "by_state": {"FL": "15.00"}, "default_state": "FL"},
}


class Base(TenantTestCase):
    company_country = "US"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        LegalParameterSet.objects.create(
            country="US", name="EE. UU. prueba",
            effective_from=dt.date(2026, 1, 1), values=PARAMETROS_US,
        )
        cls.user = cls.make_user("adm")
        cls.proyecto = Project.objects.create(name="Obra")

    def trabajador(self, nombre="Ana Gomez", tarifa="20", **extra) -> Employee:
        empleado = Employee.objects.create(full_name=nombre, hourly_rate=tarifa, **extra)
        self.proyecto.employees.add(empleado)
        return empleado

    def jornada(self, empleado, dia, horas, proyecto=None):
        """Una jornada de `horas` horas, empezando a las 7 de la mañana."""
        tz = timezone.get_current_timezone()
        entrada = dt.datetime(dia.year, dia.month, dia.day, 7, tzinfo=tz)
        return Attendance.objects.create(
            project=proyecto or self.proyecto,
            employee=empleado,
            date=dia,
            check_in=entrada,
            check_out=entrada + dt.timedelta(hours=horas),
            # Sin descuento de almuerzo: las horas de la prueba son las que se pagan.
            manual_minutes=int(horas * 60),
            manual_note="horas de la prueba",
        )

    def liquidar(self, regime, inicio=LUNES, fin=None) -> PayrollPeriod:
        periodo = PayrollPeriod.objects.create(
            start_date=inicio,
            end_date=fin or (inicio + dt.timedelta(days=6)),
            regime=regime,
            created_by=self.user,
        )
        recalculate_period(periodo, self.user)
        return periodo

    @staticmethod
    def partidas(line) -> dict:
        return {c.concept.code: c for c in line.concepts.all()}


class CalendarioTests(Base):
    def test_la_fecha_de_referencia_es_lunes(self):
        self.assertEqual(LUNES.weekday(), 0)

    def test_la_semana_laboral_empieza_donde_se_indique(self):
        miercoles = LUNES + dt.timedelta(days=2)
        self.assertEqual(week_start(miercoles, 0), LUNES)  # semana de lunes a domingo
        self.assertEqual(week_start(miercoles, 6), LUNES - dt.timedelta(days=1))  # de domingo


class RegistroTests(Base):
    def test_los_regimenes_disponibles_se_resuelven_por_codigo(self):
        self.assertEqual(get_regime(REGIME_INFORMAL).code, REGIME_INFORMAL)
        self.assertEqual(get_regime(REGIME_US_HOURLY).code, REGIME_US_HOURLY)

    def test_un_regimen_inexistente_falla_claro(self):
        with self.assertRaises(UnknownRegime):
            get_regime("marciano")

    def test_el_periodo_nace_informal(self):
        periodo = PayrollPeriod.objects.create(
            start_date=LUNES, end_date=LUNES + dt.timedelta(days=6), created_by=self.user
        )
        self.assertEqual(periodo.regime, REGIME_INFORMAL)


class InformalTests(Base):
    """El modo informal no cambia: lo que se pagaba antes se sigue pagando."""

    def test_horas_por_tarifa(self):
        empleado = self.trabajador(tarifa="20")
        for i in range(5):
            self.jornada(empleado, LUNES + dt.timedelta(days=i), 9)  # 45 h en la semana

        linea = self.liquidar(REGIME_INFORMAL).lines.get()
        # Informal no conoce las horas extra: 45 × 20 = 900.
        self.assertEqual(linea.base_amount, Decimal("900.00"))
        self.assertEqual(linea.minutes, 45 * 60)
        self.assertEqual(linea.days, 5)

    def test_el_detalle_explica_el_total(self):
        empleado = self.trabajador(tarifa="20")
        self.jornada(empleado, LUNES, 8)

        linea = self.liquidar(REGIME_INFORMAL).lines.get()
        partida = self.partidas(linea)["regular_hours"]
        self.assertEqual(partida.quantity, Decimal("8.0000"))
        self.assertEqual(partida.rate, Decimal("20.00"))
        self.assertEqual(partida.amount, linea.base_amount)

    def test_un_cambio_de_tarifa_se_aplica_desde_su_fecha(self):
        empleado = self.trabajador(tarifa="20")
        # La tarifa de partida también se deja en el historial, como hace el
        # alta real (`initial_rate`). Sin ella, el lunes no tenía ninguna
        # entrada anterior y `rate_for` caía en la tarifa *actual* del
        # trabajador, que el cambio acababa de subir a 30: el lunes se pagaba a
        # 30 y la prueba solo pasaba mientras la fecha del cambio fuera futura.
        set_rate(empleado, Decimal("20"), LUNES)
        set_rate(empleado, Decimal("30"), LUNES + dt.timedelta(days=2))
        self.jornada(empleado, LUNES, 8)  # a 20
        self.jornada(empleado, LUNES + dt.timedelta(days=2), 8)  # a 30

        linea = self.liquidar(REGIME_INFORMAL).lines.get()
        self.assertEqual(linea.base_amount, Decimal("400.00"))  # 160 + 240
        partida = self.partidas(linea)["regular_hours"]
        self.assertEqual(partida.rate, Decimal("25.00"))  # media ponderada
        self.assertIn("media", partida.detail)

    def test_pago_por_dia(self):
        supervisor = self.trabajador(
            "Sara Sup", tarifa="0", pay_type=PAY_DAILY, daily_rate="220"
        )
        for i in range(3):
            self.jornada(supervisor, LUNES + dt.timedelta(days=i), 10)

        linea = self.liquidar(REGIME_INFORMAL).lines.get()
        self.assertEqual(linea.base_amount, Decimal("660.00"))  # 3 × 220
        self.assertEqual(self.partidas(linea)["daily_rate"].quantity, Decimal("3.0000"))

    def test_dos_obras_el_mismo_dia_cuentan_un_solo_dia(self):
        otra = Project.objects.create(name="Otra obra")
        supervisor = self.trabajador(
            "Sara Sup", tarifa="0", pay_type=PAY_DAILY, daily_rate="220"
        )
        otra.employees.add(supervisor)
        self.jornada(supervisor, LUNES, 4)
        self.jornada(supervisor, LUNES, 4, proyecto=otra)

        linea = self.liquidar(REGIME_INFORMAL).lines.get()
        self.assertEqual(linea.days, 1)
        self.assertEqual(linea.base_amount, Decimal("220.00"))


class EstadosUnidosTests(Base):
    """FLSA: más de 40 horas en la semana se pagan a 1.5."""

    def test_cuarenta_y_cinco_horas_son_cuarenta_mas_cinco_a_uno_y_medio(self):
        empleado = self.trabajador(tarifa="20")
        for i in range(5):
            self.jornada(empleado, LUNES + dt.timedelta(days=i), 9)

        linea = self.liquidar(REGIME_US_HOURLY).lines.get()
        # 40 × 20 + 5 × 30 = 800 + 150
        self.assertEqual(linea.base_amount, Decimal("950.00"))

        partidas = self.partidas(linea)
        self.assertEqual(partidas["regular_hours"].quantity, Decimal("40.0000"))
        self.assertEqual(partidas["regular_hours"].amount, Decimal("800.00"))
        self.assertEqual(partidas["overtime_hours"].quantity, Decimal("5.0000"))
        self.assertEqual(partidas["overtime_hours"].rate, Decimal("30.00"))
        self.assertEqual(partidas["overtime_hours"].amount, Decimal("150.00"))

    def test_sin_pasar_de_cuarenta_no_hay_extras(self):
        empleado = self.trabajador(tarifa="20")
        for i in range(5):
            self.jornada(empleado, LUNES + dt.timedelta(days=i), 8)

        linea = self.liquidar(REGIME_US_HOURLY).lines.get()
        self.assertEqual(linea.base_amount, Decimal("800.00"))
        self.assertNotIn("overtime_hours", self.partidas(linea))

    def test_las_extras_se_cuentan_por_semana_no_por_periodo(self):
        """Dos semanas de 30 horas no generan extras aunque sumen 60 en la quincena."""
        empleado = self.trabajador(tarifa="20")
        for semana in (0, 7):
            for i in range(3):
                self.jornada(empleado, LUNES + dt.timedelta(days=semana + i), 10)

        periodo = self.liquidar(
            REGIME_US_HOURLY, inicio=LUNES, fin=LUNES + dt.timedelta(days=13)
        )
        linea = periodo.lines.get()
        self.assertEqual(linea.base_amount, Decimal("1200.00"))  # 60 h × 20
        self.assertNotIn("overtime_hours", self.partidas(linea))

    def test_cada_semana_cuenta_sus_propias_extras(self):
        empleado = self.trabajador(tarifa="20")
        for i in range(5):  # 45 h la primera semana
            self.jornada(empleado, LUNES + dt.timedelta(days=i), 9)
        for i in range(5):  # 50 h la segunda
            self.jornada(empleado, LUNES + dt.timedelta(days=7 + i), 10)

        periodo = self.liquidar(
            REGIME_US_HOURLY, inicio=LUNES, fin=LUNES + dt.timedelta(days=13)
        )
        linea = periodo.lines.get()
        # Semana 1 (45 h): 40 × 20 + 5 × 30 = 950.
        # Semana 2 (50 h): 40 × 20 + 10 × 30 = 1100.
        self.assertEqual(linea.base_amount, Decimal("2050.00"))
        self.assertEqual(self.partidas(linea)["overtime_hours"].quantity, Decimal("15.0000"))

    def test_con_cambio_de_tarifa_la_extra_usa_el_promedio_de_la_semana(self):
        """Es la regla de la FLSA: la tarifa ordinaria es el promedio ponderado."""
        empleado = self.trabajador(tarifa="20")
        # La tarifa de partida va al historial, como en el alta real: si no, los
        # días anteriores al cambio caen en la tarifa *actual*, que el cambio
        # acaba de subir, y la prueba solo pasa mientras ese día sea futuro.
        set_rate(empleado, Decimal("20"), LUNES)
        set_rate(empleado, Decimal("30"), LUNES + dt.timedelta(days=3))
        for i in range(3):  # 3 días × 9 h a 20
            self.jornada(empleado, LUNES + dt.timedelta(days=i), 9)
        for i in range(3, 5):  # 2 días × 9 h a 30
            self.jornada(empleado, LUNES + dt.timedelta(days=i), 9)

        linea = self.liquidar(REGIME_US_HOURLY).lines.get()
        # 45 h: 27 × 20 + 18 × 30 = 1080 → tarifa media 24.
        # 40 × 24 + 5 × 36 = 960 + 180 = 1140.
        self.assertEqual(linea.base_amount, Decimal("1140.00"))
        self.assertEqual(self.partidas(linea)["overtime_hours"].rate, Decimal("36.00"))

    def test_avisa_si_la_tarifa_esta_bajo_el_minimo_pero_no_bloquea(self):
        empleado = self.trabajador(tarifa="10")  # mínimo de Florida: 15
        self.jornada(empleado, LUNES, 8)

        linea = self.liquidar(REGIME_US_HOURLY).lines.get()
        self.assertEqual(linea.base_amount, Decimal("80.00"))  # se paga igual
        self.assertTrue(any("salario mínimo" in a for a in linea.warnings))

    def test_con_la_tarifa_en_regla_no_molesta(self):
        empleado = self.trabajador(tarifa="20")
        self.jornada(empleado, LUNES, 8)
        self.assertEqual(self.liquidar(REGIME_US_HOURLY).lines.get().warnings, [])

    def test_avisa_cuando_el_periodo_parte_una_semana(self):
        """Con quincenas, la semana del corte queda a medias: hay que decirlo."""
        empleado = self.trabajador(tarifa="20")
        miercoles = LUNES + dt.timedelta(days=2)
        self.jornada(empleado, miercoles, 8)

        periodo = self.liquidar(REGIME_US_HOURLY, inicio=miercoles, fin=miercoles)
        self.assertTrue(any("partida" in a for a in periodo.lines.get().warnings))

    def test_el_pago_por_dia_avisa_que_no_calcula_extras(self):
        supervisor = self.trabajador(
            "Sara Sup", tarifa="0", pay_type=PAY_DAILY, daily_rate="220"
        )
        for i in range(6):
            self.jornada(supervisor, LUNES + dt.timedelta(days=i), 10)

        linea = self.liquidar(REGIME_US_HOURLY).lines.get()
        self.assertEqual(linea.base_amount, Decimal("1320.00"))
        self.assertTrue(any("horas extra" in a for a in linea.warnings))

    def test_sin_parametros_cargados_usa_los_valores_de_la_norma_y_lo_dice(self):
        """Mejor liquidar con los valores por defecto que no liquidar.

        Pero hay que avisarlo: sin parámetros tampoco se comprueba el salario
        mínimo, y la ausencia de ese aviso parecería que todo está en regla.
        """
        LegalParameterSet.objects.all().delete()
        empleado = self.trabajador(tarifa="20")
        for i in range(5):
            self.jornada(empleado, LUNES + dt.timedelta(days=i), 9)

        linea = self.liquidar(REGIME_US_HOURLY).lines.get()
        self.assertEqual(linea.base_amount, Decimal("950.00"))
        self.assertTrue(any("parámetros legales" in a for a in linea.warnings))


class CambioDeRegimenTests(Base):
    def test_recalcular_cambiando_de_regimen_rehace_el_detalle(self):
        empleado = self.trabajador(tarifa="20")
        for i in range(5):
            self.jornada(empleado, LUNES + dt.timedelta(days=i), 9)

        periodo = self.liquidar(REGIME_INFORMAL)
        self.assertEqual(periodo.lines.get().base_amount, Decimal("900.00"))

        periodo.regime = REGIME_US_HOURLY
        periodo.save()
        recalculate_period(periodo, self.user)

        linea = periodo.lines.get()
        self.assertEqual(linea.base_amount, Decimal("950.00"))
        # El detalle corresponde al nuevo cálculo, sin partidas sueltas del anterior.
        self.assertEqual(set(self.partidas(linea)), {"regular_hours", "overtime_hours"})

    def test_el_ajuste_sobrevive_al_recalculo(self):
        from .services import set_adjustment

        empleado = self.trabajador(tarifa="20")
        self.jornada(empleado, LUNES, 8)
        periodo = self.liquidar(REGIME_INFORMAL)
        set_adjustment(periodo.lines.get(), "50", "bono", self.user)

        recalculate_period(periodo, self.user)
        linea = periodo.lines.get()
        self.assertEqual(linea.adjustment, Decimal("50.00"))
        self.assertEqual(linea.total, Decimal("210.00"))

    def test_el_detalle_siempre_suma_el_total_de_la_linea(self):
        """Aunque el redondeo de cada partida no cuadre por sí solo."""
        empleado = self.trabajador(tarifa="19.99")
        for i in range(5):
            self.jornada(empleado, LUNES + dt.timedelta(days=i), 9)

        linea = self.liquidar(REGIME_US_HOURLY).lines.get()
        suma = sum(c.amount for c in linea.concepts.all())
        self.assertEqual(suma, linea.base_amount)
