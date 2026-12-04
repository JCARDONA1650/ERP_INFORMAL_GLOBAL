"""Liquidación por hora en Estados Unidos.

Añade al modo informal lo que exige la Fair Labor Standards Act (29 U.S.C. §207):
las horas que pasan de 40 en la semana laboral se pagan a 1.5 veces la tarifa
ordinaria. El umbral, el multiplicador y el día en que empieza la semana son
parámetros legales, no constantes del código.

La tarifa ordinaria de la semana es el promedio ponderado de lo devengado entre
las horas trabajadas, que es como la define la propia norma. Con una sola tarifa
coincide con ella; con un cambio de tarifa a mitad de semana da el resultado
correcto, que calculado a ojo casi nunca sale bien.
"""
import datetime as dt
from collections import defaultdict
from decimal import Decimal

from legal.services import get_decimal, parameters_for
from workers.models import PAY_DAILY
from workers.services import rate_for

from .base import EmployeeResult, PayrollRegime, average_rate, hours, minutes_by_employee_and_day
from .informal import CONCEPT_DAILY, CONCEPT_REGULAR

CONCEPT_OVERTIME = "overtime_hours"

UMBRAL_POR_DEFECTO = Decimal("40")
MULTIPLICADOR_POR_DEFECTO = Decimal("1.5")
INICIO_SEMANA_POR_DEFECTO = 0  # lunes


def week_start(day: dt.date, starts_on: int) -> dt.date:
    """Primer día de la semana laboral a la que pertenece esa fecha."""
    return day - dt.timedelta(days=(day.weekday() - starts_on) % 7)


class UsHourlyRegime(PayrollRegime):
    code = "us_hourly"
    name = "Estados Unidos por hora"

    def compute(self, period, attendances) -> dict[int, EmployeeResult]:
        # Los de la empresa mandan sobre los del país, si los tiene.
        valores = parameters_for("US", period.end_date, period.company)
        umbral = get_decimal(valores, "overtime.weekly_threshold_hours", UMBRAL_POR_DEFECTO)
        multiplicador = get_decimal(valores, "overtime.multiplier", MULTIPLICADOR_POR_DEFECTO)
        inicio_semana = int(
            (valores.get("overtime") or {}).get("workweek_starts_on", INICIO_SEMANA_POR_DEFECTO)
        )
        minimo = self._salario_minimo(valores)
        semanas_partidas = self._semanas_partidas(period, inicio_semana)
        # Sin parámetros cargados se liquida igual, con los valores de la norma,
        # pero hay que decirlo: si no, la ausencia del aviso de salario mínimo
        # parecería que todo está en regla.
        sin_parametros = (
            "No hay parámetros legales de Estados Unidos cargados para esta fecha: "
            "se usan los valores por defecto de la FLSA y no se comprueba el salario mínimo."
            if not valores
            else None
        )

        empleados, por_dia = minutes_by_employee_and_day(attendances)
        resultados: dict[int, EmployeeResult] = {}

        for emp_id, dias in por_dia.items():
            empleado = empleados[emp_id]
            resultado = EmployeeResult(
                employee=empleado, minutes=sum(dias.values()), days=len(dias)
            )
            if empleado.pay_type == PAY_DAILY:
                self._por_dia(resultado, empleado)
            else:
                self._por_hora(
                    resultado, empleado, dias,
                    umbral=umbral, multiplicador=multiplicador,
                    inicio_semana=inicio_semana, semanas_partidas=semanas_partidas,
                    minimo=minimo,
                )
            if sin_parametros:
                resultado.warnings.append(sin_parametros)
            resultados[emp_id] = resultado

        return resultados

    # ── pago por día ──

    def _por_dia(self, resultado: EmployeeResult, empleado) -> None:
        total = empleado.daily_rate * resultado.days
        resultado.amount = total
        resultado.add(CONCEPT_DAILY, resultado.days, empleado.daily_rate, total)
        resultado.warnings.append(
            "Pago por día: no se calculan horas extra. Si la persona no es exenta, "
            "revisa su jornada semanal a mano."
        )

    # ── pago por hora, con horas extra ──

    def _por_hora(self, resultado, empleado, dias, *, umbral, multiplicador,
                  inicio_semana, semanas_partidas, minimo) -> None:
        semanas = defaultdict(lambda: {"minutos": 0, "ordinario": Decimal("0")})
        tarifas = set()

        for fecha, minutos in dias.items():
            tarifa = rate_for(empleado, fecha)
            tarifas.add(tarifa)
            semana = semanas[week_start(fecha, inicio_semana)]
            semana["minutos"] += minutos
            semana["ordinario"] += hours(minutos) * tarifa

        horas_ordinarias = Decimal("0")
        importe_ordinario = Decimal("0")
        horas_extra = Decimal("0")
        importe_extra = Decimal("0")

        for inicio, semana in sorted(semanas.items()):
            horas_semana = hours(semana["minutos"])
            tarifa_media = average_rate(semana["ordinario"], horas_semana)

            if horas_semana > umbral:
                extras = horas_semana - umbral
                horas_ordinarias += umbral
                importe_ordinario += umbral * tarifa_media
                horas_extra += extras
                importe_extra += extras * tarifa_media * multiplicador
            else:
                horas_ordinarias += horas_semana
                importe_ordinario += semana["ordinario"]

            if inicio in semanas_partidas and semana["minutos"] > 0:
                resultado.warnings.append(
                    f"La semana del {inicio:%d/%m/%Y} queda partida entre dos periodos: "
                    "las horas extra se calculan solo con los días que caen dentro de este."
                )

        resultado.amount = importe_ordinario + importe_extra
        detalle = "tarifa media de la semana" if len(tarifas) > 1 else ""
        resultado.add(
            CONCEPT_REGULAR, horas_ordinarias,
            average_rate(importe_ordinario, horas_ordinarias), importe_ordinario, detalle,
        )
        resultado.add(
            CONCEPT_OVERTIME, horas_extra,
            average_rate(importe_extra, horas_extra), importe_extra,
            f"más de {umbral:g} h/semana (FLSA)" if horas_extra else "",
        )

        self._avisar_salario_minimo(resultado, tarifas, minimo)

    # ── avisos ──

    @staticmethod
    def _salario_minimo(valores: dict) -> Decimal | None:
        """Mínimo aplicable: el del estado configurado, o el federal."""
        estado = (valores.get("minimum_wage") or {}).get("default_state")
        if estado:
            por_estado = get_decimal(valores, f"minimum_wage.by_state.{estado}")
            if por_estado is not None:
                return por_estado
        return get_decimal(valores, "minimum_wage.federal")

    @staticmethod
    def _avisar_salario_minimo(resultado, tarifas, minimo) -> None:
        """Señala, sin bloquear: puede haber razones y el pago no debe detenerse."""
        if minimo is None or not tarifas:
            return
        menor = min(tarifas)
        if menor < minimo:
            resultado.warnings.append(
                f"La tarifa aplicada ({menor}) está por debajo del salario mínimo "
                f"vigente ({minimo}). Revísalo antes de pagar."
            )

    @staticmethod
    def _semanas_partidas(period, inicio_semana: int) -> set:
        """Semanas laborales que el periodo corta por la mitad.

        La FLSA cuenta las horas extra por semana laboral completa, no por
        periodo de pago. Cuando la quincena parte una semana, lo que se calcula
        aquí solo ve los días de este lado del corte; el aviso lo deja dicho en
        lugar de dar por bueno un número que puede no serlo.
        """
        partidas = set()
        primera = week_start(period.start_date, inicio_semana)
        if primera < period.start_date:
            partidas.add(primera)
        ultima = week_start(period.end_date, inicio_semana)
        if ultima + dt.timedelta(days=6) > period.end_date:
            partidas.add(ultima)
        return partidas
