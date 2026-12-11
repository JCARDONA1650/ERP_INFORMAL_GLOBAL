"""Prestaciones sociales: prima, cesantías, intereses, vacaciones y liquidación.

Las cifras están calculadas a mano con números redondos para que cualquiera
pueda rehacerlas con una calculadora. El trabajador de referencia gana
1.200.000, cobra auxilio de transporte de 150.000 y lleva vinculado todo 2026,
así que su base de prestaciones es 1.350.000 y su base de vacaciones 1.200.000.

Parámetros de la prueba: SMMLV 1.000.000, auxilio 150.000, intereses 12 %.
"""
import datetime as dt
from decimal import Decimal

from finance.models import ProjectExpense
from legal.models import LegalParameterSet
from projects.models import Project
from tenants.testing import TenantTestCase
from workers.models import PAY_MONTHLY, Employee

from .models import (
    REGIME_CO_CESANTIAS,
    REGIME_CO_FORMAL,
    REGIME_CO_INTERESES,
    REGIME_CO_LIQUIDACION,
    REGIME_CO_PRIMA,
    REGIME_CO_VACACIONES,
    STATUS_CLOSED,
    PayrollConcept,
    PayrollLine,
    PayrollLineConcept,
    PayrollPeriod,
)
from .novelties import (
    INCAPACIDAD_GENERAL,
    LICENCIA_NO_REMUNERADA,
    SUSPENSION,
    PayrollNovelty,
)
from .regimes.prestaciones import (
    dias_liquidables,
    inicio_semestre,
    valor_intereses,
    valor_vacaciones,
)
from .services import close_period, cruces_de_periodo, recalculate_period
from .tests_colombia import PARAMETROS

ANIO = (dt.date(2026, 1, 1), dt.date(2026, 12, 31))
SEMESTRE_2 = (dt.date(2026, 7, 1), dt.date(2026, 12, 31))


class Base(TenantTestCase):
    company_slug = "andinas"
    company_country = "CO"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        LegalParameterSet.objects.create(
            country="CO", name="Prueba", effective_from=dt.date(2026, 1, 1), values=PARAMETROS
        )
        cls.user = cls.make_user("adm")
        cls.obra = Project.objects.create(name="Torre Chapinero")

    def trabajador(self, salario="1200000", **extra) -> Employee:
        datos = {
            "full_name": extra.pop("nombre", "Ana Gomez"),
            "pay_type": PAY_MONTHLY,
            "monthly_salary": salario,
            "arl_risk_class": "v",
            "hourly_rate": "0",
            "hire_date": dt.date(2026, 1, 1),
        }
        datos.update(extra)
        empleado = Employee.objects.create(**datos)
        self.obra.employees.add(empleado)
        return empleado

    def liquidar(self, regime, rango=ANIO, **extra) -> PayrollPeriod:
        periodo = PayrollPeriod.objects.create(
            start_date=rango[0], end_date=rango[1], regime=regime,
            created_by=self.user, **extra,
        )
        recalculate_period(periodo, self.user)
        return periodo

    def ya_liquidado(self, empleado, inicio, fin, *, cerrado=True, **partidas) -> PayrollPeriod:
        """Un periodo de nómina mensual que ya pasó, con las partidas indicadas.

        Es lo que leerán las prestaciones para promediar lo variable y para
        descontar las vacaciones que ya se cobraron.
        """
        periodo = PayrollPeriod.objects.create(
            start_date=inicio, end_date=fin, regime=REGIME_CO_FORMAL,
            created_by=self.user, status=STATUS_CLOSED if cerrado else "OPEN",
        )
        linea = PayrollLine.objects.create(period=periodo, employee=empleado, hourly_rate="0")
        for codigo, importe in partidas.items():
            PayrollLineConcept.objects.create(
                line=linea, concept=PayrollConcept.objects.get(code=codigo),
                quantity=Decimal("1"), rate=importe, amount=importe,
            )
        return periodo

    @staticmethod
    def partidas(linea) -> dict:
        return {c.concept.code: c for c in linea.concepts.all()}

    def unica(self, periodo) -> PayrollLine:
        lineas = list(periodo.lines.all())
        self.assertEqual(len(lineas), 1, [f"{l.employee}" for l in lineas])
        return lineas[0]


class DiasQueCuentanTests(Base):
    """No todo el tiempo vinculado cuenta para una prestación."""

    def test_un_semestre_completo_son_ciento_ochenta_dias(self):
        self.assertEqual(dias_liquidables(*SEMESTRE_2, []), 180)

    def test_un_anio_completo_son_trescientos_sesenta(self):
        self.assertEqual(dias_liquidables(*ANIO, []), 360)

    def test_la_licencia_no_remunerada_no_cuenta(self):
        empleado = self.trabajador()
        novedad = PayrollNovelty.objects.create(
            employee=empleado, kind=LICENCIA_NO_REMUNERADA,
            start_date=dt.date(2026, 8, 1), end_date=dt.date(2026, 8, 10),
        )
        self.assertEqual(dias_liquidables(*SEMESTRE_2, [novedad]), 170)

    def test_la_suspension_tampoco(self):
        empleado = self.trabajador()
        novedad = PayrollNovelty.objects.create(
            employee=empleado, kind=SUSPENSION,
            start_date=dt.date(2026, 8, 1), end_date=dt.date(2026, 8, 3),
        )
        self.assertEqual(dias_liquidables(*SEMESTRE_2, [novedad]), 177)

    def test_la_incapacidad_si_cuenta(self):
        """El contrato sigue vivo: esos días causan prima y cesantías."""
        empleado = self.trabajador()
        novedad = PayrollNovelty.objects.create(
            employee=empleado, kind=INCAPACIDAD_GENERAL,
            start_date=dt.date(2026, 8, 1), end_date=dt.date(2026, 8, 20),
        )
        self.assertEqual(dias_liquidables(*SEMESTRE_2, [novedad]), 180)

    def test_el_semestre_sale_de_la_fecha(self):
        self.assertEqual(inicio_semestre(dt.date(2026, 6, 30)), dt.date(2026, 1, 1))
        self.assertEqual(inicio_semestre(dt.date(2026, 7, 1)), dt.date(2026, 7, 1))


class PrimaTests(Base):
    def test_un_semestre_completo_paga_medio_mes(self):
        self.trabajador()
        periodo = self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2)
        linea = self.unica(periodo)
        # (1.200.000 + 150.000) × 180 / 360
        self.assertEqual(linea.earnings_amount, Decimal("675000"))
        self.assertEqual(linea.total, Decimal("675000"))
        self.assertEqual(linea.days, 180)

    def test_el_auxilio_de_transporte_entra_en_la_base(self):
        """Quien gana más de 2 SMMLV no lo cobra, y su prima se nota."""
        self.trabajador(salario="2500000")
        linea = self.unica(self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2))
        self.assertEqual(linea.earnings_amount, Decimal("1250000"))  # sin auxilio

    def test_quien_entra_a_mitad_de_semestre_cobra_lo_suyo(self):
        self.trabajador(hire_date=dt.date(2026, 10, 1))
        linea = self.unica(self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2))
        self.assertEqual(linea.days, 90)
        self.assertEqual(linea.earnings_amount, Decimal("337500"))

    def test_la_licencia_no_remunerada_baja_la_prima(self):
        empleado = self.trabajador()
        PayrollNovelty.objects.create(
            employee=empleado, kind=LICENCIA_NO_REMUNERADA,
            start_date=dt.date(2026, 8, 1), end_date=dt.date(2026, 8, 10),
        )
        linea = self.unica(self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2))
        self.assertEqual(linea.days, 170)
        self.assertEqual(linea.earnings_amount, Decimal("637500"))

    def test_las_horas_extra_ya_liquidadas_suben_la_base(self):
        """La prima se paga sobre lo que de verdad se ganó, no sobre el básico."""
        empleado = self.trabajador()
        self.ya_liquidado(
            empleado, dt.date(2026, 7, 1), dt.date(2026, 7, 31),
            hora_extra_diurna=Decimal("300000"),
        )
        linea = self.unica(self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2))
        # 300.000 en seis meses = 50.000 al mes → base 1.400.000
        self.assertEqual(linea.earnings_amount, Decimal("700000"))

    def test_avisa_si_hay_nominas_sin_cerrar_en_el_rango(self):
        empleado = self.trabajador()
        self.ya_liquidado(
            empleado, dt.date(2026, 7, 1), dt.date(2026, 7, 31), cerrado=False,
            hora_extra_diurna=Decimal("300000"),
        )
        linea = self.unica(self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2))
        self.assertTrue(any("sin cerrar" in a for a in linea.warnings), linea.warnings)

    def test_avisa_si_el_rango_pasa_de_un_semestre(self):
        self.trabajador()
        linea = self.unica(self.liquidar(REGIME_CO_PRIMA, ANIO))
        self.assertTrue(any("semestre" in a for a in linea.warnings), linea.warnings)

    def test_el_salario_integral_no_causa_prima(self):
        self.trabajador(salario="15000000", integral_salary=True)
        linea = self.unica(self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2))
        self.assertEqual(linea.total, Decimal("0"))
        self.assertTrue(any("integral" in a for a in linea.warnings), linea.warnings)

    def test_avisa_si_la_misma_persona_está_en_dos_liquidaciones_que_se_cruzan(self):
        """Dos obras se liquidan por separado a propósito, y eso es legítimo.

        Lo que no puede pasar en silencio es que un trabajador esté en las dos:
        la prestación se paga por el tiempo vinculado, que es el mismo, así que
        cada una le pagaría la prima entera.
        """
        otra = Project.objects.create(name="Otra obra")
        empleado = self.trabajador()
        otra.employees.add(empleado)

        primero = self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2, project=self.obra)
        segundo = self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2, project=otra)

        # El aviso se consulta al mostrar, no se guarda al calcular: por eso lo
        # dicen **los dos**, y no solo el que se recalculó después. Guardado en
        # la línea, quien cerrara el primero sin volver a recalcularlo no lo
        # veía nunca.
        del_segundo = cruces_de_periodo(segundo, [empleado.pk])[empleado.pk]
        self.assertIn("También está en la liquidación", del_segundo)
        self.assertIn("Torre Chapinero", del_segundo)
        self.assertIn("no se le pague dos veces", del_segundo)

        del_primero = cruces_de_periodo(primero, [empleado.pk])[empleado.pk]
        self.assertIn("Otra obra", del_primero)

    def test_la_nomina_por_asistencia_no_avisa_de_eso(self):
        """Dos obras no se pagan dos veces cuando cada una paga sus marcaciones:
        avisar ahí sería alarmar por lo normal."""
        otra = Project.objects.create(name="Otra obra")
        empleado = self.trabajador()
        otra.employees.add(empleado)

        self.liquidar(REGIME_CO_FORMAL, (dt.date(2026, 12, 1), dt.date(2026, 12, 15)), project=self.obra)
        segundo = self.liquidar(
            REGIME_CO_FORMAL, (dt.date(2026, 12, 1), dt.date(2026, 12, 15)), project=otra
        )
        self.assertEqual(cruces_de_periodo(segundo, [empleado.pk]), {})

    def test_un_integral_por_debajo_de_su_piso_sí_causa_prima(self):
        """El pacto integral no vale por debajo de 13 SMMLV (aquí, 13.000.000).

        Dejar de pagar la prima por una casilla marcada en un contrato que la
        ley no reconoce es justo lo que el piso existe para impedir.
        """
        self.trabajador(salario="700000", integral_salary=True)
        linea = self.unica(self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2))
        self.assertGreater(linea.total, Decimal("0"))
        self.assertTrue(
            any("no llega a su mínimo legal" in a for a in linea.warnings), linea.warnings
        )

    def test_quien_ya_se_fue_no_entra(self):
        """Lo suyo se paga en su liquidación definitiva, no aquí."""
        self.trabajador()
        self.trabajador(nombre="Beto Ruiz", termination_date=dt.date(2026, 8, 31), active=False)
        periodo = self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2)
        self.assertEqual(self.unica(periodo).employee.full_name, "Ana Gomez")

    def test_sin_salario_mensual_lo_dice_en_vez_de_inventarlo(self):
        self.trabajador(salario="0")
        linea = self.unica(self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2))
        self.assertEqual(linea.total, Decimal("0"))
        self.assertTrue(any("salario mensual" in a for a in linea.warnings), linea.warnings)


class CesantiasTests(Base):
    def test_un_anio_completo_paga_un_mes(self):
        self.trabajador()
        linea = self.unica(self.liquidar(REGIME_CO_CESANTIAS, ANIO))
        self.assertEqual(linea.days, 360)
        self.assertEqual(linea.earnings_amount, Decimal("1350000"))

    def test_medio_anio_paga_la_mitad(self):
        self.trabajador(hire_date=dt.date(2026, 7, 1))
        linea = self.unica(self.liquidar(REGIME_CO_CESANTIAS, ANIO))
        self.assertEqual(linea.earnings_amount, Decimal("675000"))

    def test_recuerda_que_van_al_fondo(self):
        self.trabajador()
        linea = self.unica(self.liquidar(REGIME_CO_CESANTIAS, ANIO))
        self.assertTrue(any("fondo" in a for a in linea.warnings), linea.warnings)


class InteresesTests(Base):
    def test_un_anio_completo_paga_el_doce_por_ciento(self):
        self.trabajador()
        linea = self.unica(self.liquidar(REGIME_CO_INTERESES, ANIO))
        # Cesantías 1.350.000 × 12 %
        self.assertEqual(linea.earnings_amount, Decimal("162000"))

    def test_medio_anio_paga_la_cuarta_parte(self):
        """Los días entran dos veces: en la cesantía y en el tiempo que se tuvo."""
        self.trabajador(hire_date=dt.date(2026, 7, 1))
        linea = self.unica(self.liquidar(REGIME_CO_INTERESES, ANIO))
        self.assertEqual(linea.earnings_amount, Decimal("40500"))  # 675.000 × 6 %

    def test_la_formula_es_la_de_la_ley(self):
        self.assertEqual(
            valor_intereses(Decimal("1350000"), 360, Decimal("0.12")), Decimal("162000")
        )
        self.assertEqual(
            valor_intereses(Decimal("675000"), 180, Decimal("0.12")), Decimal("40500")
        )


class VacacionesTests(Base):
    def test_un_anio_completo_paga_quince_dias(self):
        self.trabajador()
        linea = self.unica(self.liquidar(REGIME_CO_VACACIONES, ANIO))
        # 1.200.000 × 360 / 720 = medio mes de salario
        self.assertEqual(linea.earnings_amount, Decimal("600000"))

    def test_el_auxilio_de_transporte_no_entra(self):
        self.trabajador()
        linea = self.unica(self.liquidar(REGIME_CO_VACACIONES, ANIO))
        self.assertNotEqual(linea.earnings_amount, Decimal("675000"))

    def test_las_horas_extra_no_entran_pero_el_recargo_nocturno_si(self):
        empleado = self.trabajador()
        self.ya_liquidado(
            empleado, dt.date(2026, 3, 1), dt.date(2026, 3, 31),
            hora_extra_diurna=Decimal("600000"), recargo_nocturno=Decimal("240000"),
        )
        linea = self.unica(self.liquidar(REGIME_CO_VACACIONES, ANIO))
        # Solo el recargo: 240.000 en doce meses = 20.000 al mes → base 1.220.000
        self.assertEqual(linea.earnings_amount, Decimal("610000"))

    def test_se_descuenta_lo_que_ya_cobro_por_vacaciones(self):
        empleado = self.trabajador()
        self.ya_liquidado(
            empleado, dt.date(2026, 5, 1), dt.date(2026, 5, 31),
            vacaciones_disfrutadas=Decimal("200000"),
        )
        linea = self.unica(self.liquidar(REGIME_CO_VACACIONES, ANIO))
        self.assertEqual(linea.earnings_amount, Decimal("400000"))

    def test_si_ya_cobro_mas_de_lo_causado_no_queda_nada_y_lo_dice(self):
        empleado = self.trabajador()
        self.ya_liquidado(
            empleado, dt.date(2026, 5, 1), dt.date(2026, 5, 31),
            vacaciones_disfrutadas=Decimal("900000"),
        )
        linea = self.unica(self.liquidar(REGIME_CO_VACACIONES, ANIO))
        self.assertEqual(linea.total, Decimal("0"))
        self.assertTrue(any("no queda nada" in a for a in linea.warnings), linea.warnings)

    def test_el_salario_integral_si_causa_vacaciones(self):
        """El artículo 132 las deja fuera del pacto de salario integral."""
        self.trabajador(salario="15000000", integral_salary=True)
        linea = self.unica(self.liquidar(REGIME_CO_VACACIONES, ANIO))
        self.assertEqual(linea.earnings_amount, Decimal("7500000"))

    def test_avisa_del_limite_de_compensar_en_dinero(self):
        self.trabajador()
        linea = self.unica(self.liquidar(REGIME_CO_VACACIONES, ANIO))
        self.assertTrue(any("mitad" in a for a in linea.warnings), linea.warnings)

    def test_la_formula_es_la_de_la_ley(self):
        self.assertEqual(valor_vacaciones(Decimal("1200000"), 360), Decimal("600000"))


class LiquidacionFinalTests(Base):
    SEPTIEMBRE = (dt.date(2026, 9, 1), dt.date(2026, 9, 30))

    def retirado(self, **extra) -> Employee:
        extra.setdefault("termination_date", dt.date(2026, 9, 30))
        extra.setdefault("active", False)
        return self.trabajador(**extra)

    def test_paga_las_cuatro_prestaciones_pendientes(self):
        self.retirado()
        linea = self.unica(self.liquidar(REGIME_CO_LIQUIDACION, self.SEPTIEMBRE))
        partidas = self.partidas(linea)
        # Prima: 90 días del semestre (julio a septiembre) sobre 1.350.000
        self.assertEqual(partidas["prima_servicios"].amount, Decimal("337500"))
        # Cesantías: 270 días del año sobre 1.350.000
        self.assertEqual(partidas["cesantias"].amount, Decimal("1012500"))
        # Intereses: 1.012.500 × 270 × 12 % / 360
        self.assertEqual(partidas["intereses_cesantias"].amount, Decimal("91125"))
        # Vacaciones: 270 días de contrato sobre 1.200.000, entre 720
        self.assertEqual(partidas["vacaciones_compensadas"].amount, Decimal("450000"))
        self.assertEqual(linea.total, Decimal("1891125"))

    def test_solo_entra_quien_se_va_en_el_rango(self):
        self.trabajador()  # sigue trabajando
        self.retirado(nombre="Beto Ruiz")
        periodo = self.liquidar(REGIME_CO_LIQUIDACION, self.SEPTIEMBRE)
        self.assertEqual(self.unica(periodo).employee.full_name, "Beto Ruiz")

    def test_quien_se_fue_otro_mes_no_entra(self):
        self.retirado(termination_date=dt.date(2026, 8, 31))
        periodo = self.liquidar(REGIME_CO_LIQUIDACION, self.SEPTIEMBRE)
        self.assertEqual(periodo.lines.count(), 0)

    def test_las_vacaciones_ya_disfrutadas_se_descuentan(self):
        empleado = self.retirado()
        self.ya_liquidado(
            empleado, dt.date(2026, 4, 1), dt.date(2026, 4, 30),
            vacaciones_disfrutadas=Decimal("150000"),
        )
        partidas = self.partidas(self.unica(self.liquidar(REGIME_CO_LIQUIDACION, self.SEPTIEMBRE)))
        self.assertEqual(partidas["vacaciones_compensadas"].amount, Decimal("300000"))

    def test_el_salario_integral_solo_liquida_vacaciones(self):
        self.retirado(salario="15000000", integral_salary=True)
        partidas = self.partidas(self.unica(self.liquidar(REGIME_CO_LIQUIDACION, self.SEPTIEMBRE)))
        self.assertNotIn("prima_servicios", partidas)
        self.assertNotIn("cesantias", partidas)
        self.assertEqual(partidas["vacaciones_compensadas"].amount, Decimal("5625000"))

    def test_un_integral_por_debajo_de_su_piso_liquida_prima_y_cesantías(self):
        self.retirado(salario="700000", integral_salary=True)
        partidas = self.partidas(self.unica(self.liquidar(REGIME_CO_LIQUIDACION, self.SEPTIEMBRE)))
        self.assertIn("prima_servicios", partidas)
        self.assertIn("cesantias", partidas)

    def test_recuerda_lo_que_no_calcula(self):
        self.retirado()
        linea = self.unica(self.liquidar(REGIME_CO_LIQUIDACION, self.SEPTIEMBRE))
        aviso = " ".join(linea.warnings)
        self.assertIn("indemnización", aviso)
        self.assertIn("nómina ordinaria", aviso)

    def test_la_prima_del_retiro_coincide_con_la_del_semestre(self):
        """La misma fórmula en los dos sitios: no hay dos primas distintas."""
        empleado = self.retirado()
        delFinal = self.partidas(
            self.unica(self.liquidar(REGIME_CO_LIQUIDACION, self.SEPTIEMBRE))
        )["prima_servicios"].amount

        empleado.termination_date = None
        empleado.active = True
        empleado.save()
        delSemestre = self.partidas(
            self.unica(self.liquidar(REGIME_CO_PRIMA, (dt.date(2026, 7, 1), dt.date(2026, 9, 30))))
        )["prima_servicios"].amount
        self.assertEqual(delFinal, delSemestre)


class CostoYFinanzasTests(Base):
    """Una prima no se vuelve a cargar a la obra: ya entró como provisión."""

    def test_cerrar_una_prestacion_no_crea_gasto(self):
        self.trabajador()
        periodo = self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2)
        close_period(periodo, self.user)
        self.assertEqual(ProjectExpense.objects.filter(payroll_period=periodo).count(), 0)

    def test_se_puede_pedir_que_si_lo_cargue(self):
        """Quien empieza a usar el sistema a mitad de año no provisionó nada."""
        self.trabajador()
        periodo = self.liquidar(REGIME_CO_PRIMA, SEMESTRE_2, posts_expense=True)
        close_period(periodo, self.user)
        gasto = ProjectExpense.objects.get(payroll_period=periodo)
        self.assertEqual(gasto.amount, Decimal("675000"))

    def test_la_nomina_mensual_sigue_cargando_a_la_obra(self):
        periodo = PayrollPeriod.objects.create(
            start_date=dt.date(2026, 12, 1), end_date=dt.date(2026, 12, 15),
            regime=REGIME_CO_FORMAL, created_by=self.user,
        )
        self.assertTrue(periodo.charges_finance)
        self.assertFalse(periodo.is_benefit_settlement)

    def test_una_prestacion_no_carga_salvo_que_se_diga(self):
        periodo = PayrollPeriod.objects.create(
            start_date=SEMESTRE_2[0], end_date=SEMESTRE_2[1],
            regime=REGIME_CO_PRIMA, created_by=self.user,
        )
        self.assertTrue(periodo.is_benefit_settlement)
        self.assertFalse(periodo.charges_finance)
        periodo.posts_expense = True
        self.assertTrue(periodo.charges_finance)

    def test_las_mismas_fechas_admiten_prestaciones_distintas(self):
        """Las cesantías y los intereses del año comparten rango y no chocan."""
        self.trabajador()
        self.liquidar(REGIME_CO_CESANTIAS, ANIO)
        self.liquidar(REGIME_CO_INTERESES, ANIO)
        self.assertEqual(PayrollPeriod.objects.filter(start_date=ANIO[0]).count(), 2)
