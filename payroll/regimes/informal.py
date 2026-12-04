"""Liquidación informal: horas por tarifa, sin deducciones.

Es como la empresa muestra liquidaba a mano antes de la aplicación, y sigue
siendo válida en los dos países: lo único que cambia es la moneda. No calcula
seguridad social ni recargos; para eso están los regímenes de cada país.
"""
from decimal import Decimal

from workers.models import PAY_DAILY
from workers.services import rate_for

from .base import EmployeeResult, PayrollRegime, average_rate, hours, minutes_by_employee_and_day

CONCEPT_REGULAR = "regular_hours"
CONCEPT_DAILY = "daily_rate"


class InformalRegime(PayrollRegime):
    code = "informal"
    name = "Informal (horas × tarifa)"

    def compute(self, period, attendances) -> dict[int, EmployeeResult]:
        empleados, por_dia = minutes_by_employee_and_day(attendances)
        resultados: dict[int, EmployeeResult] = {}

        for emp_id, dias in por_dia.items():
            empleado = empleados[emp_id]
            resultado = EmployeeResult(
                employee=empleado,
                minutes=sum(dias.values()),
                days=len(dias),
            )
            if empleado.pay_type == PAY_DAILY:
                self._por_dia(resultado, empleado)
            else:
                self._por_hora(resultado, empleado, dias)
            resultados[emp_id] = resultado

        return resultados

    def _por_dia(self, resultado: EmployeeResult, empleado) -> None:
        """Supervisores: un valor fijo por día trabajado."""
        total = empleado.daily_rate * resultado.days
        resultado.amount = total
        resultado.add(CONCEPT_DAILY, resultado.days, empleado.daily_rate, total)

    def _por_hora(self, resultado: EmployeeResult, empleado, dias) -> None:
        """Cada día con la tarifa que estaba vigente ese día.

        Así un cambio de tarifa a mitad de quincena queda bien repartido, que es
        justo lo que a mano se calculaba mal.
        """
        total = Decimal("0")
        tarifas = set()
        for fecha, minutos in sorted(dias.items()):
            tarifa = rate_for(empleado, fecha)
            tarifas.add(tarifa)
            total += hours(minutos) * tarifa

        resultado.amount = total
        horas = hours(resultado.minutes)
        detalle = "tarifa media del periodo" if len(tarifas) > 1 else ""
        resultado.add(CONCEPT_REGULAR, horas, average_rate(total, horas), total, detalle)
