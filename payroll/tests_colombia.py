"""Nómina formal de Colombia.

Las cifras de estas pruebas están calculadas a mano con números redondos, para
que cualquiera pueda rehacerlas con una calculadora y ver si el motor acierta.
Si un cambio mueve un peso, tiene que saltar aquí y no en el desprendible de
alguien.

Parámetros de la prueba: SMMLV 1.000.000, auxilio 150.000, jornada 48/8.
"""
import datetime as dt
from decimal import Decimal

from django.utils import timezone

from attendance.models import Attendance
from legal.models import LegalParameterSet
from projects.models import Project
from tenants.testing import TenantTestCase
from workers.models import CONTRACT_APRENDIZ, PAY_HOURLY, PAY_MONTHLY, Employee

from .models import REGIME_CO_FORMAL, PayrollPeriod
from .novelties import (
    AUSENCIA,
    INCAPACIDAD_GENERAL,
    LICENCIA_NO_REMUNERADA,
    VACACIONES,
    PayrollNovelty,
)
from .regimes.colombia import dias_nomina, peso_dia
from .services import BelowMinimumWage, close_period, recalculate_period

QUINCENA_INICIO = dt.date(2026, 12, 1)
QUINCENA_FIN = dt.date(2026, 12, 15)
LUNES = dt.date(2026, 12, 7)
DOMINGO = dt.date(2026, 12, 6)
FESTIVO = dt.date(2026, 12, 8)  # Inmaculada Concepción
LUNES_LLANO = dt.date(2026, 12, 14)  # lunes cuyo día siguiente no es festivo

PARAMETROS = {
    "smmlv": "1000000",
    "auxilio_transporte": "150000",
    "jornada_semanal_horas": "48",
    "jornada_diaria_horas": "8",
    "hora_nocturna_desde": "19:00",
    "hora_nocturna_hasta": "06:00",
    "recargos": {
        "nocturno": "35",
        "dominical_festivo": "75",
        "extra_diurna": "25",
        "extra_nocturna": "75",
    },
    "seguridad_social": {
        "salud": {"empleado": "4", "empleador": "8.5"},
        "pension": {"empleado": "4", "empleador": "12"},
        "fsp": {"desde_smmlv": "4", "tasa": "1"},
    },
    "arl": {"clase_v": "6.96"},
    "parafiscales": {"sena": "2", "icbf": "3", "caja_compensacion": "4"},
    "prestaciones": {
        "prima": "8.33",
        "cesantias": "8.33",
        "intereses_cesantias": "12",
        "vacaciones": "4.17",
    },
    "topes": {"ibc_minimo_smmlv": "1", "ibc_maximo_smmlv": "25"},
}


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
        }
        datos.update(extra)
        empleado = Employee.objects.create(**datos)
        self.obra.employees.add(empleado)
        return empleado

    def jornada(self, empleado, dia, desde_hora, horas):
        tz = timezone.get_current_timezone()
        entrada = dt.datetime(dia.year, dia.month, dia.day, desde_hora, tzinfo=tz)
        salida = entrada + dt.timedelta(hours=horas)
        return Attendance.objects.create(
            project=self.obra, employee=empleado, date=dia,
            check_in=entrada, check_out=salida,
            # Sin descuento de almuerzo: las horas de la prueba son las que se pagan.
            manual_minutes=int(horas * 60), manual_note="horas de la prueba",
        )

    def liquidar(self, inicio=QUINCENA_INICIO, fin=QUINCENA_FIN) -> PayrollPeriod:
        periodo = PayrollPeriod.objects.create(
            start_date=inicio, end_date=fin, regime=REGIME_CO_FORMAL, created_by=self.user
        )
        recalculate_period(periodo, self.user)
        return periodo

    @staticmethod
    def partidas(linea) -> dict:
        return {c.concept.code: c for c in linea.concepts.all()}


class DiasDeNominaTests(Base):
    """En Colombia el mes de nómina son 30 días, tenga el calendario los que tenga."""

    def test_el_treinta_y_uno_no_cuenta(self):
        self.assertEqual(peso_dia(dt.date(2026, 1, 31)), 0)
        self.assertEqual(dias_nomina(dt.date(2026, 1, 16), dt.date(2026, 1, 31)), 15)

    def test_un_mes_completo_siempre_son_treinta(self):
        for primero, ultimo in (
            (dt.date(2026, 1, 1), dt.date(2026, 1, 31)),
            (dt.date(2026, 4, 1), dt.date(2026, 4, 30)),
            (dt.date(2026, 2, 1), dt.date(2026, 2, 28)),
        ):
            self.assertEqual(dias_nomina(primero, ultimo), 30, primero)

    def test_la_segunda_quincena_de_febrero_son_quince(self):
        self.assertEqual(dias_nomina(dt.date(2026, 2, 16), dt.date(2026, 2, 28)), 15)

    def test_la_primera_quincena_siempre_son_quince(self):
        self.assertEqual(dias_nomina(QUINCENA_INICIO, QUINCENA_FIN), 15)


class SalarioYAuxilioTests(Base):
    def test_quincena_completa_con_auxilio(self):
        """1.200.000 al mes: 40.000 al día × 15 = 600.000, más medio auxilio."""
        self.trabajador()
        linea = self.liquidar().lines.get()
        partidas = self.partidas(linea)

        self.assertEqual(partidas["salario_basico"].amount, Decimal("600000"))
        self.assertEqual(partidas["salario_basico"].quantity, Decimal("15.0000"))
        self.assertEqual(partidas["auxilio_transporte"].amount, Decimal("75000"))
        self.assertEqual(linea.earnings_amount, Decimal("675000"))

    def test_las_deducciones_son_el_ocho_por_ciento_del_ibc(self):
        """El auxilio de transporte no cotiza: el IBC son 600.000."""
        self.trabajador()
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertEqual(partidas["salud_empleado"].amount, Decimal("24000"))
        self.assertEqual(partidas["pension_empleado"].amount, Decimal("24000"))

    def test_el_neto_es_lo_devengado_menos_lo_descontado(self):
        self.trabajador()
        linea = self.liquidar().lines.get()
        self.assertEqual(linea.deductions_amount, Decimal("48000"))
        self.assertEqual(linea.base_amount, Decimal("627000"))  # 675.000 − 48.000

    def test_los_aportes_de_la_empresa(self):
        self.trabajador()
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertEqual(partidas["salud_empleador"].amount, Decimal("51000"))  # 8,5 %
        self.assertEqual(partidas["pension_empleador"].amount, Decimal("72000"))  # 12 %
        self.assertEqual(partidas["arl"].amount, Decimal("41760"))  # 6,96 %
        self.assertEqual(partidas["sena"].amount, Decimal("12000"))
        self.assertEqual(partidas["icbf"].amount, Decimal("18000"))
        self.assertEqual(partidas["caja_compensacion"].amount, Decimal("24000"))

    def test_los_intereses_son_el_doce_por_ciento_de_las_cesantias_del_periodo(self):
        """Doce provisiones así suman el 12 % de la cesantía anual, que es lo que
        se paga en enero. Prorratearlas otra vez por los días las dejaría en la
        doceava parte de lo que corresponde."""
        self.trabajador()
        partidas = self.partidas(self.liquidar().lines.get())
        cesantias = partidas["prov_cesantias"].amount
        self.assertAlmostEqual(
            partidas["prov_intereses_cesantias"].amount / cesantias,
            Decimal("0.12"),
            places=3,
        )

    def test_las_provisiones_incluyen_el_auxilio_salvo_en_vacaciones(self):
        self.trabajador()
        partidas = self.partidas(self.liquidar().lines.get())
        # Prima y cesantías sobre 675.000; vacaciones solo sobre el salario.
        self.assertEqual(partidas["prov_prima"].amount, Decimal("56228"))
        self.assertEqual(partidas["prov_cesantias"].amount, Decimal("56228"))
        self.assertEqual(partidas["prov_vacaciones"].amount, Decimal("25020"))
        # 12 % de las cesantías del periodo: 56.227,5 × 0,12.
        self.assertEqual(partidas["prov_intereses_cesantias"].amount, Decimal("6747"))

    def test_lo_que_le_cuesta_a_la_empresa_no_es_el_neto(self):
        self.trabajador()
        linea = self.liquidar().lines.get()
        self.assertEqual(linea.employer_amount, Decimal("218760"))
        self.assertEqual(linea.provisions_amount, Decimal("144223"))
        # 675.000 + 218.760 + 144.223
        self.assertEqual(linea.employer_cost, Decimal("1037983"))
        self.assertGreater(linea.employer_cost, linea.total)

    def test_el_detalle_suma_exactamente_lo_guardado(self):
        self.trabajador()
        linea = self.liquidar().lines.get()
        porTipo = {"earning": Decimal(0), "deduction": Decimal(0),
                   "employer": Decimal(0), "provision": Decimal(0)}
        for partida in linea.concepts.all():
            porTipo[partida.concept.kind] += partida.amount
        self.assertEqual(porTipo["earning"], linea.earnings_amount)
        self.assertEqual(porTipo["deduction"], linea.deductions_amount)
        self.assertEqual(porTipo["employer"], linea.employer_amount)
        self.assertEqual(porTipo["provision"], linea.provisions_amount)

    def test_por_encima_de_dos_salarios_minimos_no_hay_auxilio(self):
        self.trabajador(salario="2500000")
        self.assertNotIn("auxilio_transporte", self.partidas(self.liquidar().lines.get()))

    def test_justo_en_dos_salarios_minimos_todavia_hay_auxilio(self):
        self.trabajador(salario="2000000")
        self.assertIn("auxilio_transporte", self.partidas(self.liquidar().lines.get()))


class VinculoTests(Base):
    def test_quien_entra_a_mitad_de_quincena_cobra_desde_su_ingreso(self):
        self.trabajador(hire_date=dt.date(2026, 12, 11))
        linea = self.liquidar().lines.get()
        # Del 11 al 15 son 5 días.
        self.assertEqual(linea.days, 5)
        self.assertEqual(self.partidas(linea)["salario_basico"].amount, Decimal("200000"))

    def test_quien_se_retira_cobra_hasta_su_ultimo_dia(self):
        self.trabajador(termination_date=dt.date(2026, 12, 10))
        self.assertEqual(self.liquidar().lines.get().days, 10)

    def test_quien_no_estuvo_vinculado_no_aparece(self):
        self.trabajador(hire_date=dt.date(2027, 1, 1))
        self.assertEqual(self.liquidar().lines.count(), 0)

    def test_se_paga_aunque_no_haya_marcado_asistencia(self):
        """En nómina formal se paga el contrato, no las marcaciones."""
        self.trabajador()
        self.assertEqual(Attendance.objects.count(), 0)
        self.assertEqual(self.liquidar().lines.get().base_amount, Decimal("627000"))

    def test_sin_salario_mensual_se_avisa_en_vez_de_inventar(self):
        empleado = self.trabajador(salario="0")
        self.jornada(empleado, LUNES, 7, 8)
        linea = self.liquidar().lines.get()
        self.assertEqual(linea.earnings_amount, Decimal("0"))
        self.assertTrue(any("salario mensual" in a for a in linea.warnings))


class NovedadesTests(Base):
    def novedad(self, empleado, kind, desde, hasta, **extra):
        return PayrollNovelty.objects.create(
            employee=empleado, kind=kind, start_date=desde, end_date=hasta, **extra
        )

    def test_la_incapacidad_descuenta_dias_y_se_paga_al_porcentaje(self):
        """Con 2 SMMLV el 66,67 % queda por encima del mínimo y se paga tal cual."""
        empleado = self.trabajador(salario="2000000")
        self.novedad(empleado, INCAPACIDAD_GENERAL, dt.date(2026, 12, 1), dt.date(2026, 12, 3))
        partidas = self.partidas(self.liquidar().lines.get())

        # 12 días de salario y 3 de incapacidad al 66,67 % de 66.666,67.
        self.assertEqual(partidas["salario_basico"].quantity, Decimal("12.0000"))
        self.assertEqual(partidas["salario_basico"].amount, Decimal("800000"))
        self.assertEqual(partidas["incapacidad"].quantity, Decimal("3.0000"))
        self.assertEqual(partidas["incapacidad"].amount, Decimal("133340"))  # 44.446,67 × 3

    def test_durante_la_incapacidad_no_se_causa_auxilio(self):
        empleado = self.trabajador()
        self.novedad(empleado, INCAPACIDAD_GENERAL, dt.date(2026, 12, 1), dt.date(2026, 12, 3))
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertEqual(partidas["auxilio_transporte"].quantity, Decimal("12.0000"))

    def test_la_incapacidad_no_cotiza_como_salario(self):
        """El IBC sale del salario, no de lo que paga la EPS."""
        empleado = self.trabajador()
        self.novedad(empleado, INCAPACIDAD_GENERAL, dt.date(2026, 12, 1), dt.date(2026, 12, 3))
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertEqual(partidas["salud_empleado"].amount, Decimal("19200"))  # 4 % de 480.000

    def test_avisa_de_las_reglas_propias_de_la_incapacidad(self):
        empleado = self.trabajador()
        self.novedad(empleado, INCAPACIDAD_GENERAL, dt.date(2026, 12, 1), dt.date(2026, 12, 3))
        self.assertTrue(
            any("incapacidad" in a for a in self.liquidar().lines.get().warnings)
        )

    def test_la_ausencia_injustificada_no_se_paga(self):
        empleado = self.trabajador()
        self.novedad(empleado, AUSENCIA, dt.date(2026, 12, 1), dt.date(2026, 12, 2))
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertEqual(partidas["salario_basico"].quantity, Decimal("13.0000"))
        self.assertNotIn("incapacidad", partidas)

    def test_la_licencia_no_remunerada_tampoco(self):
        empleado = self.trabajador()
        self.novedad(empleado, LICENCIA_NO_REMUNERADA, dt.date(2026, 12, 1), dt.date(2026, 12, 5))
        self.assertEqual(
            self.partidas(self.liquidar().lines.get())["salario_basico"].quantity,
            Decimal("10.0000"),
        )

    def test_las_vacaciones_se_pagan_completas(self):
        empleado = self.trabajador()
        self.novedad(empleado, VACACIONES, dt.date(2026, 12, 1), dt.date(2026, 12, 5))
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertEqual(partidas["vacaciones_disfrutadas"].quantity, Decimal("5.0000"))
        self.assertEqual(partidas["vacaciones_disfrutadas"].amount, Decimal("200000"))

    def test_una_novedad_que_empieza_antes_solo_cuenta_sus_dias_del_periodo(self):
        empleado = self.trabajador()
        self.novedad(empleado, VACACIONES, dt.date(2026, 11, 25), dt.date(2026, 12, 4))
        self.assertEqual(
            self.partidas(self.liquidar().lines.get())["vacaciones_disfrutadas"].quantity,
            Decimal("4.0000"),
        )

    def test_dos_novedades_el_mismo_dia_no_se_cuentan_dos_veces(self):
        empleado = self.trabajador()
        self.novedad(empleado, VACACIONES, dt.date(2026, 12, 1), dt.date(2026, 12, 3))
        self.novedad(empleado, AUSENCIA, dt.date(2026, 12, 2), dt.date(2026, 12, 4))
        partidas = self.partidas(self.liquidar().lines.get())
        # 3 de vacaciones + 1 de ausencia = 4 días fuera del salario.
        self.assertEqual(partidas["salario_basico"].quantity, Decimal("11.0000"))

    def test_el_porcentaje_de_la_novedad_se_puede_ajustar(self):
        empleado = self.trabajador()
        self.novedad(
            empleado, INCAPACIDAD_GENERAL, dt.date(2026, 12, 1), dt.date(2026, 12, 2),
            percentage=Decimal("100"),
        )
        self.assertEqual(
            self.partidas(self.liquidar().lines.get())["incapacidad"].amount, Decimal("80000")
        )


class RecargosTests(Base):
    """Los recargos salen de la asistencia; el salario del mes ya paga la hora ordinaria."""

    def test_la_hora_nocturna_ordinaria_solo_cobra_el_recargo(self):
        empleado = self.trabajador()
        # De 20:00 a 24:00 del lunes: 4 horas nocturnas, dentro de la jornada diaria.
        self.jornada(empleado, LUNES, 20, 4)
        partidas = self.partidas(self.liquidar().lines.get())

        # Valor hora = 1.200.000 / 240 = 5.000. Recargo 35 % → 1.750 × 4 = 7.000.
        self.assertEqual(partidas["recargo_nocturno"].quantity, Decimal("4.0000"))
        self.assertEqual(partidas["recargo_nocturno"].amount, Decimal("7000"))

    def test_el_domingo_lleva_su_recargo(self):
        empleado = self.trabajador()
        self.jornada(empleado, DOMINGO, 8, 8)  # 8 horas diurnas en domingo
        partidas = self.partidas(self.liquidar().lines.get())
        # 5.000 × 75 % = 3.750 × 8 = 30.000.
        self.assertEqual(partidas["recargo_dominical"].amount, Decimal("30000"))

    def test_un_festivo_cuenta_igual_que_un_domingo(self):
        empleado = self.trabajador()
        self.jornada(empleado, FESTIVO, 8, 8)
        self.assertEqual(
            self.partidas(self.liquidar().lines.get())["recargo_dominical"].amount,
            Decimal("30000"),
        )

    def test_la_hora_extra_cobra_la_hora_completa_mas_su_recargo(self):
        empleado = self.trabajador()
        self.jornada(empleado, LUNES, 7, 10)  # 8 ordinarias + 2 extra diurnas
        partidas = self.partidas(self.liquidar().lines.get())
        # 5.000 × 1,25 = 6.250 × 2 = 12.500.
        self.assertEqual(partidas["hora_extra_diurna"].quantity, Decimal("2.0000"))
        self.assertEqual(partidas["hora_extra_diurna"].amount, Decimal("12500"))

    def test_las_extras_son_las_ultimas_horas_del_turno(self):
        empleado = self.trabajador()
        # De 14:00 a 02:00: 5 diurnas y 7 nocturnas. La jornada diaria son 8,
        # así que las 4 últimas —todas nocturnas— son extra.
        self.jornada(empleado, LUNES_LLANO, 14, 12)
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertEqual(partidas["recargo_nocturno"].quantity, Decimal("3.0000"))
        self.assertEqual(partidas["hora_extra_nocturna"].quantity, Decimal("4.0000"))
        self.assertNotIn("hora_extra_diurna", partidas)

    def test_un_turno_que_cruza_la_medianoche_a_un_festivo_cambia_de_franja(self):
        """El 8 de diciembre es festivo: las horas pasada la medianoche ya son suyas."""
        empleado = self.trabajador()
        self.jornada(empleado, LUNES, 14, 12)  # del lunes 7 a las 02:00 del festivo
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertEqual(partidas["hora_extra_nocturna"].quantity, Decimal("2.0000"))
        self.assertEqual(
            partidas["hora_extra_dominical_nocturna"].quantity, Decimal("2.0000")
        )

    def test_un_turno_que_cruza_al_domingo_cambia_de_franja(self):
        empleado = self.trabajador()
        sabado = DOMINGO - dt.timedelta(days=1)
        # De 22:00 del sábado a 02:00 del domingo: 2 h nocturnas y 2 h dominicales nocturnas.
        self.jornada(empleado, sabado, 22, 4)
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertEqual(partidas["recargo_nocturno"].quantity, Decimal("2.0000"))
        self.assertEqual(partidas["recargo_dominical"].quantity, Decimal("2.0000"))

    def test_el_descuento_de_almuerzo_se_reparte_entre_las_franjas(self):
        empleado = self.trabajador()
        jornada = self.jornada(empleado, LUNES, 7, 10)
        jornada.manual_minutes = 9 * 60  # una hora menos de almuerzo
        jornada.save()
        partidas = self.partidas(self.liquidar().lines.get())
        # 9 horas pagadas: 8 ordinarias y 1 extra.
        self.assertEqual(partidas["hora_extra_diurna"].quantity, Decimal("1.0000"))


class CasosEspecialesTests(Base):
    def test_el_salario_integral_no_causa_prima_ni_cesantias_pero_si_vacaciones(self):
        """El artículo 132 del CST deja las vacaciones fuera del pacto integral."""
        self.trabajador(salario="14000000", integral_salary=True)
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertNotIn("auxilio_transporte", partidas)
        self.assertNotIn("prov_prima", partidas)
        self.assertNotIn("prov_cesantias", partidas)
        self.assertNotIn("prov_intereses_cesantias", partidas)
        self.assertIn("prov_vacaciones", partidas)

    def test_el_salario_integral_cotiza_sobre_el_setenta_por_ciento(self):
        self.trabajador(salario="14000000", integral_salary=True)
        partidas = self.partidas(self.liquidar().lines.get())
        # Quincena: 7.000.000 × 70 % = 4.900.000 de IBC; salud 4 % = 196.000.
        self.assertEqual(partidas["salud_empleado"].amount, Decimal("196000"))

    def test_el_ibc_no_baja_del_minimo_legal(self):
        """Media jornada con medio salario mínimo: el IBC sube al mínimo proporcional."""
        self.trabajador(salario="400000")
        linea = self.liquidar().lines.get()
        partidas = self.partidas(linea)
        # Devengado salarial 200.000; mínimo proporcional 500.000 → salud 20.000.
        self.assertEqual(partidas["salud_empleado"].amount, Decimal("20000"))
        self.assertTrue(any("mínimo legal" in a for a in linea.warnings))

    def test_el_fondo_de_solidaridad_aplica_desde_cuatro_salarios(self):
        self.trabajador(salario="4000000")
        partidas = self.partidas(self.liquidar().lines.get())
        # IBC 2.000.000 × 1 % = 20.000.
        self.assertEqual(partidas["fsp"].amount, Decimal("20000"))

    def test_por_debajo_del_tope_no_hay_fondo_de_solidaridad(self):
        self.trabajador()
        self.assertNotIn("fsp", self.partidas(self.liquidar().lines.get()))

    def test_sin_clase_de_riesgo_no_se_liquida_arl_y_se_avisa(self):
        self.trabajador(arl_risk_class="")
        linea = self.liquidar().lines.get()
        self.assertNotIn("arl", self.partidas(linea))
        self.assertTrue(any("clase de riesgo" in a for a in linea.warnings))

    def test_el_aprendiz_se_senala_para_revisar(self):
        self.trabajador(contract_type=CONTRACT_APRENDIZ)
        self.assertTrue(
            any("aprendizaje" in a for a in self.liquidar().lines.get().warnings)
        )

    def test_sin_parametros_cargados_lo_dice_en_vez_de_callarse(self):
        LegalParameterSet.objects.all().delete()
        self.trabajador()
        linea = self.liquidar().lines.get()
        self.assertTrue(any("parámetros legales" in a for a in linea.warnings))


class ExoneracionTests(Base):
    """Artículo 114-1 del Estatuto Tributario."""

    def activar(self, tope="10"):
        juego = LegalParameterSet.objects.get(company__isnull=True)
        juego.values = {**PARAMETROS, "exoneracion_114_1": {"aplica": True, "tope_smmlv": tope}}
        juego.save()

    def test_exonera_sena_icbf_y_salud_de_la_empresa(self):
        self.activar()
        self.trabajador()
        partidas = self.partidas(self.liquidar().lines.get())
        for codigo in ("sena", "icbf", "salud_empleador"):
            self.assertNotIn(codigo, partidas, codigo)
        # Lo demás se sigue liquidando.
        self.assertIn("pension_empleador", partidas)
        self.assertIn("caja_compensacion", partidas)

    def test_no_exonera_por_encima_del_tope(self):
        self.activar()
        self.trabajador(salario="12000000")
        self.assertIn("sena", self.partidas(self.liquidar().lines.get()))

    def test_el_trabajador_sigue_pagando_lo_suyo(self):
        self.activar()
        self.trabajador()
        self.assertIn("salud_empleado", self.partidas(self.liquidar().lines.get()))


class FinanzasTests(Base):
    def test_el_gasto_que_llega_a_finanzas_es_el_costo_de_la_empresa(self):
        """Lo que sale de caja por un trabajador no es su neto."""
        from .services import close_period

        self.trabajador()
        periodo = self.liquidar()
        linea = periodo.lines.get()

        close_period(periodo, self.user)
        gasto = periodo.expenses.get()
        self.assertEqual(gasto.amount, linea.employer_cost)
        self.assertNotEqual(gasto.amount, linea.total)


class ParametrosIncompletosTests(Base):
    """Cuando falta un valor legal se avisa; no se revienta ni se inventa."""

    def sin_recargos(self):
        valores = {k: v for k, v in PARAMETROS.items() if k != "recargos"}
        LegalParameterSet.objects.filter(country="CO").update(values=valores)

    def test_un_domingo_de_noche_sin_recargos_cargados_no_detiene_la_nomina(self):
        """Antes se sumaban dos tasas nulas y la liquidación entera se caía."""
        self.sin_recargos()
        empleado = self.trabajador()
        self.jornada(empleado, DOMINGO, 20, 4)  # domingo de 20:00 a medianoche

        linea = self.liquidar().lines.get()
        partidas = self.partidas(linea)
        self.assertNotIn("recargo_dominical", partidas)
        self.assertNotIn("recargo_nocturno", partidas)
        self.assertTrue(any("Faltan" in a for a in linea.warnings), linea.warnings)


class RelojDeLaEmpresaTests(Base):
    """El cálculo usa la hora de la obra, la pida quien la pida."""

    def test_se_liquida_con_la_hora_local_aunque_nadie_la_active(self):
        """Un comando o una tarea programada no pasan por el middleware que la
        activa. Sin esto, las cuatro horas de noche de Bogotá se clasificaban
        con la hora de Greenwich y el recargo salía donde no era."""
        empleado = self.trabajador()
        self.jornada(empleado, LUNES_LLANO, 20, 4)  # 20:00 a medianoche

        with timezone.override(None):
            periodo = self.liquidar()

        partidas = self.partidas(periodo.lines.get())
        self.assertEqual(partidas["recargo_nocturno"].quantity, Decimal("4.0000"))
        self.assertNotIn("recargo_dominical", partidas)


class LoQueEncontroLaRevisionTests(Base):
    """Cuatro reglas que la liquidación aplicaba mal y se vieron revisando la demo."""

    def test_el_salario_integral_no_cobra_recargos_aparte(self):
        """El artículo 132 del CST dice que ya los compensa."""
        empleado = self.trabajador(salario="14000000", integral_salary=True)
        self.jornada(empleado, DOMINGO, 20, 4)  # domingo de noche

        linea = self.liquidar().lines.get()
        partidas = self.partidas(linea)
        self.assertNotIn("recargo_dominical", partidas)
        self.assertNotIn("recargo_nocturno", partidas)
        # Las horas se cuentan igual: el desprendible tiene que mostrarlas.
        self.assertEqual(linea.minutes, 4 * 60)

    def test_el_aprendiz_no_causa_prima_ni_cesantias(self):
        """El aprendizaje no es contrato de trabajo: no causa prestaciones."""
        self.trabajador(contract_type=CONTRACT_APRENDIZ)
        partidas = self.partidas(self.liquidar().lines.get())
        for codigo in ("prov_prima", "prov_cesantias", "prov_intereses_cesantias",
                       "prov_vacaciones"):
            self.assertNotIn(codigo, partidas)

    def test_la_incapacidad_no_baja_del_minimo_legal(self):
        """El 66,67 % de un sueldo mínimo dejaría el auxilio bajo el mínimo."""
        empleado = self.trabajador(salario="1000000")  # un SMMLV exacto
        PayrollNovelty.objects.create(
            employee=empleado, kind=INCAPACIDAD_GENERAL,
            start_date=dt.date(2026, 12, 2), end_date=dt.date(2026, 12, 4),
        )
        linea = self.liquidar().lines.get()
        partidas = self.partidas(linea)
        # Tres días al mínimo diario (1.000.000 / 30), no al 66,67 %.
        self.assertEqual(partidas["incapacidad"].amount, Decimal("100000"))
        self.assertTrue(any("mínimo" in a for a in linea.warnings), linea.warnings)

    def test_quien_cobra_por_hora_no_entra_en_la_nomina_formal(self):
        """Se liquida en el modo informal; aquí solo dejaba una línea en cero."""
        self.trabajador(nombre="Ana Gomez")
        porHora = Employee.objects.create(
            full_name="Beto Ruiz", pay_type=PAY_HOURLY, hourly_rate="9500"
        )
        self.obra.employees.add(porHora)
        self.jornada(porHora, LUNES_LLANO, 7, 8)

        periodo = self.liquidar()
        self.assertEqual(
            [l.employee.full_name for l in periodo.lines.all()], ["Ana Gomez"]
        )

    def test_la_extra_en_festivo_sigue_al_recargo_dominical(self):
        """Era un valor suelto: cuando el dominical subió, la extra se quedó
        atrás y cada hora se pagó por debajo."""
        valores = {**PARAMETROS, "recargos": {**PARAMETROS["recargos"], "dominical_festivo": "90"}}
        LegalParameterSet.objects.filter(country="CO").update(values=valores)

        empleado = self.trabajador()
        self.jornada(empleado, FESTIVO, 7, 10)  # dos horas por encima de la jornada

        partidas = self.partidas(self.liquidar().lines.get())
        # Hora de 1.200.000 / 240 = 5.000. Extra festiva = 1 + 0,90 + 0,25.
        self.assertEqual(partidas["hora_extra_dominical_diurna"].rate, Decimal("10750"))
        # Y el recargo de las ordinarias del día sube con él: 90 % de 5.000.
        self.assertEqual(partidas["recargo_dominical"].rate, Decimal("4500"))


class SalarioBajoElMinimoTests(Base):
    """Un salario por debajo del mínimo no puede pasar en una nota entre otras.

    El SMMLV de estas pruebas es 1.000.000 (ver `PARAMETROS`).
    """

    def linea(self, empleado, periodo):
        return periodo.lines.get(employee=empleado)

    def test_un_contrato_por_debajo_del_minimo_se_marca(self):
        empleado = self.trabajador(salario="700000")
        periodo = self.liquidar()
        linea = self.linea(empleado, periodo)
        self.assertTrue(linea.below_minimum)
        self.assertTrue(any("por debajo del mínimo" in a for a in linea.warnings))

    def test_el_aviso_dice_las_dos_cifras_con_puntos(self):
        self.trabajador(salario="700000")
        periodo = self.liquidar()
        aviso = next(a for a in periodo.lines.first().warnings if "del contrato" in a)
        self.assertIn("700.000", aviso)
        self.assertIn("1.000.000", aviso)

    def test_justo_en_el_minimo_no_se_marca(self):
        empleado = self.trabajador(salario="1000000")
        self.assertFalse(self.linea(empleado, self.liquidar()).below_minimum)

    def test_un_aprendiz_no_se_marca(self):
        """El aprendizaje tiene su propia tabla: por debajo del mínimo es legal."""
        empleado = self.trabajador(salario="500000", contract_type=CONTRACT_APRENDIZ)
        self.assertFalse(self.linea(empleado, self.liquidar()).below_minimum)

    def test_un_salario_integral_se_mide_contra_el_suyo(self):
        """El integral no se compara con el mínimo, sino con 13 SMMLV.

        Antes se daba por bueno cualquier integral «porque va muy por encima
        del mínimo». Eso es la regla, no la garantía: 700.000 de integral no es
        un salario alto, es un contrato inválido que se liquidaría sin prima ni
        cesantías.
        """
        empleado = self.trabajador(salario="700000", integral_salary=True)
        linea = self.linea(empleado, self.liquidar())
        self.assertTrue(linea.below_minimum)
        self.assertTrue(any("mínimo del integral" in a for a in linea.warnings))

    def test_un_integral_sobre_los_13_smmlv_no_se_marca(self):
        empleado = self.trabajador(salario="13000000", integral_salary=True)
        self.assertFalse(self.linea(empleado, self.liquidar()).below_minimum)


class IntegralInvalidoSeLiquidaComoOrdinarioTests(Base):
    """Un integral por debajo de su piso **se paga** como ordinario, no solo se avisa.

    Antes se avisaba y se seguía liquidando como integral: sin auxilio, sin
    recargos, sin prima y sin cesantías, cotizando sobre el 70 %. El aviso decía
    una cosa y el desprendible hacía otra, y lo que firmaba el cierre era el
    desprendible. Pagaba de menos con un papel que decía lo contrario.

    El SMMLV de estas pruebas es 1.000.000, así que el piso del integral es
    13.000.000.
    """

    def test_cobra_auxilio_de_transporte(self):
        self.trabajador(salario="700000", integral_salary=True)
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertIn("auxilio_transporte", partidas)

    def test_cobra_recargos_y_horas_extra(self):
        empleado = self.trabajador(salario="700000", integral_salary=True)
        self.jornada(empleado, DOMINGO, 20, 4)  # domingo de noche
        self.jornada(empleado, LUNES_LLANO, 7, 10)  # dos horas por encima de la jornada
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertIn("recargo_dominical", partidas)
        self.assertIn("hora_extra_diurna", partidas)

    def test_causa_prima_y_cesantias(self):
        self.trabajador(salario="700000", integral_salary=True)
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertIn("prov_prima", partidas)
        self.assertIn("prov_cesantias", partidas)
        self.assertIn("prov_intereses_cesantias", partidas)
        self.assertIn("prov_vacaciones", partidas)

    def test_cotiza_sobre_el_cien_por_ciento(self):
        """Sin el 70 % del integral: ese descuento es la contrapartida de un
        pacto que aquí no es válido."""
        self.trabajador(salario="700000", integral_salary=True)
        partidas = self.partidas(self.liquidar().lines.get())
        # Quincena: 350.000 de devengado, pero el IBC no baja del mínimo
        # proporcional (500.000) → salud 4 % = 20.000.
        self.assertEqual(partidas["salud_empleado"].amount, Decimal("20000"))

    def test_el_desprendible_dice_que_se_liquidó_como_ordinario(self):
        self.trabajador(salario="700000", integral_salary=True)
        linea = self.liquidar().lines.get()
        self.assertTrue(
            any("se liquidó como salario ordinario" in a for a in linea.warnings),
            linea.warnings,
        )
        # Y ya no dice lo contrario en la misma línea.
        self.assertFalse(
            any("no causa prima, cesantías ni auxilio" in a for a in linea.warnings),
            linea.warnings,
        )

    def test_el_integral_válido_sigue_liquidándose_como_integral(self):
        """El arreglo no puede llevarse por delante el caso normal."""
        empleado = self.trabajador(salario="14000000", integral_salary=True)
        self.jornada(empleado, DOMINGO, 20, 4)
        partidas = self.partidas(self.liquidar().lines.get())
        self.assertNotIn("auxilio_transporte", partidas)
        self.assertNotIn("recargo_dominical", partidas)
        self.assertNotIn("prov_prima", partidas)
        self.assertIn("prov_vacaciones", partidas)

    def test_el_aviso_no_cita_el_articulo_132_cuando_el_tope_es_otro(self):
        """El 13 es editable. Citar «10 más el 30 %» junto a otra cifra es
        citar una norma que no es la que se está aplicando."""
        valores = {**PARAMETROS, "topes": {**PARAMETROS["topes"], "salario_integral_smmlv": "2"}}
        LegalParameterSet.objects.filter(country="CO").update(values=valores)
        self.trabajador(salario="700000", integral_salary=True)
        aviso = next(
            a for a in self.liquidar().lines.get().warnings if "mínimo del integral" in a
        )
        self.assertIn("2 SMMLV", aviso)
        self.assertNotIn("30 %", aviso)
        self.assertIn("parámetros legales cargados", aviso)

    def test_no_se_cierra_sin_que_alguien_responda_por_ello(self):
        self.trabajador(salario="700000")
        periodo = self.liquidar()
        with self.assertRaises(BelowMinimumWage) as caso:
            close_period(periodo, self.user)
        self.assertIn("Ana Gomez", caso.exception.nombres)
        periodo.refresh_from_db()
        self.assertTrue(periodo.is_open)

    def test_confirmándolo_sí_se_cierra(self):
        """El tiempo parcial cobra en proporción: es legal y hay que poder cerrarlo."""
        self.trabajador(salario="700000")
        periodo = self.liquidar()
        close_period(periodo, self.user, allow_below_minimum=True)
        periodo.refresh_from_db()
        self.assertFalse(periodo.is_open)

    def test_sin_nadie_por_debajo_se_cierra_sin_preguntar(self):
        self.trabajador(salario="1200000")
        periodo = self.liquidar()
        close_period(periodo, self.user)
        periodo.refresh_from_db()
        self.assertFalse(periodo.is_open)
