"""Contrato común de los modos de liquidación.

Cada país tiene sus reglas y cambian con la ley. Separarlas en estrategias hace
que añadir un país no toque el motor: el orquestador sigue siendo el mismo
—recoge la asistencia, pide el cálculo, escribe las líneas, cierra el periodo— y
lo único propio de cada régimen es cómo se convierte el tiempo trabajado en
dinero.
"""
import datetime as dt
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

MINUTOS_POR_HORA = Decimal(60)


@dataclass
class ConceptAmount:
    """Una partida del cálculo: cuánto, a qué tarifa y cuánto suma."""

    code: str
    quantity: Decimal
    rate: Decimal
    amount: Decimal
    detail: str = ""


@dataclass
class EmployeeResult:
    """Lo que le corresponde a un trabajador en el periodo."""

    employee: object
    minutes: int = 0
    days: int = 0
    amount: Decimal = Decimal("0")
    concepts: list[ConceptAmount] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    # Hay avisos que son una nota y hay avisos que son un problema legal. Este
    # lo es: un salario por debajo del mínimo no se puede cerrar sin que
    # alguien lo mire y responda por ello.
    below_minimum: bool = False

    def add(self, code: str, quantity, rate, amount, detail: str = "") -> None:
        if not amount and not quantity:
            return
        self.concepts.append(
            ConceptAmount(
                code=code,
                quantity=Decimal(quantity),
                rate=Decimal(rate),
                amount=Decimal(amount),
                detail=detail,
            )
        )


class PayrollRegime:
    """Un modo de liquidación."""

    code: str = ""
    name: str = ""
    # Las liquidaciones de prestaciones no miran la asistencia: no tiene sentido
    # recorrer medio año de marcaciones para calcular una prima.
    uses_attendance: bool = True

    def compute(self, period, attendances) -> dict[int, EmployeeResult]:
        """{employee_id: resultado} a partir de la asistencia del periodo."""
        raise NotImplementedError


# ───────────────── utilidades compartidas ─────────────────


def minutes_by_employee_and_day(attendances) -> tuple[dict, dict]:
    """Agrupa la asistencia en `{empleado}` y `{empleado: {fecha: minutos}}`.

    Un trabajador puede tener jornada en dos obras el mismo día: para el pago
    cuentan como **un** día y como la suma de los minutos.

    Una jornada sin minutos pero con hora de entrada sí cuenta como día
    trabajado: es lo que cobra quien va por día aunque la salida no se registrara.
    """
    empleados: dict[int, object] = {}
    por_dia: dict[int, dict[dt.date, int]] = defaultdict(lambda: defaultdict(int))

    for att in attendances:
        trabajados = att.worked_minutes()
        if trabajados <= 0 and not att.check_in:
            continue
        empleados[att.employee_id] = att.employee
        por_dia[att.employee_id][att.date] += trabajados

    return empleados, por_dia


def hours(minutes: int) -> Decimal:
    return Decimal(minutes) / MINUTOS_POR_HORA


def average_rate(amount: Decimal, horas: Decimal) -> Decimal:
    """Tarifa media efectiva. Con una sola tarifa coincide con ella."""
    return (amount / horas) if horas else Decimal("0")
