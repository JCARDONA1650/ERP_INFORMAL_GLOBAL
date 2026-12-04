"""Nómina: orquestación del cálculo, ajustes y cierre de periodos.

Las reglas de cada país viven en `payroll/regimes/`. Lo de aquí es lo que no
cambia de un país a otro: recoger la asistencia, guardar las líneas con su
detalle, conservar los ajustes, cerrar el periodo y llevarlo a Finanzas.
"""
import logging
from collections import defaultdict
from decimal import ROUND_FLOOR, Decimal

from django.db import transaction
from django.utils import timezone

from accounts.services import audit
from attendance.models import Attendance
from core.money import money, quantum_for
from workers.models import PAY_DAILY
from workers.services import rate_for

from .models import (
    STATUS_CLOSED,
    STATUS_OPEN,
    PayrollConcept,
    PayrollLine,
    PayrollLineConcept,
    PayrollPeriod,
)
from .regimes import get_regime

logger = logging.getLogger(__name__)


class PayrollError(Exception):
    """Operación de nómina no permitida (p. ej. periodo cerrado)."""


def _ensure_open(period: PayrollPeriod):
    if not period.is_open:
        raise PayrollError("El periodo está cerrado y no admite cambios.")


def _attendances_for(period: PayrollPeriod):
    qs = Attendance.objects.select_related("employee", "project").filter(
        date__range=(period.start_date, period.end_date)
    )
    if period.project_id:
        qs = qs.filter(project=period.project)
    return qs


def _concept_map(codes) -> dict:
    """Conceptos del catálogo que hacen falta, por código."""
    return {c.code: c for c in PayrollConcept.objects.filter(code__in=set(codes))}


def _write_concepts(line: PayrollLine, partidas, catalogo: dict) -> None:
    """Guarda el detalle del cálculo de una línea.

    Cada partida se redondea a la moneda y la diferencia que deje el redondeo se
    carga a la partida más grande: el detalle tiene que sumar exactamente el total
    de la línea, o deja de explicarlo.
    """
    line.concepts.all().delete()
    if not partidas:
        return

    importes = [money(p.amount, line.currency) for p in partidas]
    diferencia = line.base_amount - sum(importes)
    if diferencia:
        mayor = max(range(len(importes)), key=lambda i: abs(importes[i]))
        importes[mayor] += diferencia

    PayrollLineConcept.objects.bulk_create(
        [
            PayrollLineConcept(
                line=line,
                concept=catalogo[partida.code],
                quantity=partida.quantity.quantize(Decimal("0.0001")),
                rate=money(partida.rate, line.currency),
                amount=importe,
                detail=partida.detail,
            )
            for partida, importe in zip(partidas, importes)
            if partida.code in catalogo
        ]
    )


@transaction.atomic
def recalculate_period(period: PayrollPeriod, user=None) -> PayrollPeriod:
    """Recalcula las líneas del periodo desde la asistencia, según su régimen.

    El régimen decide cómo se convierte el tiempo en dinero; esto escribe el
    resultado. Se conservan los ajustes ya hechos: una línea sin asistencia pero
    con ajuste se deja en cero base para no perderlo.
    """
    _ensure_open(period)
    regimen = get_regime(period.regime)
    resultados = regimen.compute(period, list(_attendances_for(period)))

    existing = {line.employee_id: line for line in period.lines.select_related("employee")}

    for emp_id, line in existing.items():
        if emp_id in resultados:
            continue
        if line.adjustment:
            line.minutes, line.days, line.base_amount = 0, 0, Decimal("0.00")
            line.warnings = []
            line.save()
            line.concepts.all().delete()
        else:
            line.delete()

    catalogo = _concept_map(
        partida.code for resultado in resultados.values() for partida in resultado.concepts
    )

    for emp_id, resultado in resultados.items():
        empleado = resultado.employee
        line = existing.get(emp_id) or PayrollLine(period=period, employee=empleado)
        line.minutes = resultado.minutes
        line.days = resultado.days
        line.hourly_rate = rate_for(empleado, period.end_date)
        line.currency = empleado.currency or period.company.currency
        # El redondeo depende de la moneda: en pesos no hay centavos que repartir.
        line.base_amount = money(resultado.amount, line.currency)
        line.warnings = resultado.warnings
        line.save()
        _write_concepts(line, resultado.concepts, catalogo)

    audit(
        user, "recalcular", "PayrollPeriod", period.pk,
        f"{len(resultados)} trabajadores · régimen {period.regime}",
    )
    logger.info(
        "Nómina recalculada: periodo=%s regimen=%s trabajadores=%s",
        period.pk, period.regime, len(resultados),
    )
    return period


@transaction.atomic
def set_adjustment(line: PayrollLine, amount, reason: str, user=None) -> PayrollLine:
    """Aplica un ajuste (+/-) a una línea. Exige motivo y periodo abierto."""
    _ensure_open(line.period)
    amount = Decimal(str(amount))
    if amount != 0 and not reason.strip():
        raise PayrollError("Todo ajuste requiere un motivo.")
    line.adjustment = money(amount, line.currency or line.period.company.currency)
    line.notes = reason.strip()
    line.save()
    audit(user, "ajuste", "PayrollLine", line.pk, f"{line.adjustment}: {line.notes}")
    return line


def _amounts_by_project(period: PayrollPeriod) -> dict:
    """{empleado_id: {proyecto_id: peso}} para repartir el pago entre las obras.

    Son **pesos de reparto**, no el pago en sí: el total que se reparte siempre es
    el de la línea ya liquidada. Se usan las horas a tarifa ordinaria porque es lo
    que mide cuánto trabajó la persona en cada obra; lo que añade el régimen por
    encima (las horas extra, por ejemplo) se reparte en esa misma proporción.
    """
    qs = _attendances_for(period).select_related("employee")
    result: dict = defaultdict(lambda: defaultdict(lambda: Decimal("0")))
    seen_days = defaultdict(set)
    for att in qs.order_by("date", "project_id"):
        emp = att.employee
        worked = att.worked_minutes()
        if worked <= 0 and not att.check_in:
            continue
        if emp.pay_type == PAY_DAILY:
            if att.date not in seen_days[emp.pk]:
                seen_days[emp.pk].add(att.date)
                result[emp.pk][att.project_id] += emp.daily_rate
        else:
            result[emp.pk][att.project_id] += Decimal(worked) / Decimal(60) * rate_for(emp, att.date)
    return result


def _split_amount(total: Decimal, weights: dict, currency: str) -> dict:
    """Reparte `total` proporcionalmente a `weights`; la suma siempre da `total`.

    El resto se asigna a quien más fracción perdió al truncar. La unidad del
    reparto es la de la moneda: centavos en dólares, pesos enteros en COP.
    """
    quantum = quantum_for(currency)
    keys = sorted(weights)
    weight_sum = sum(weights.values())
    if weight_sum <= 0:
        return {keys[0]: total}
    raw = {k: total * weights[k] / weight_sum for k in keys}
    floors = {k: raw[k].quantize(quantum, rounding=ROUND_FLOOR) for k in keys}
    leftover = int((total - sum(floors.values())) / quantum)
    for k in sorted(keys, key=lambda k: raw[k] - floors[k], reverse=True)[:leftover]:
        floors[k] += quantum
    return floors


def payroll_by_project(period: PayrollPeriod) -> dict:
    """{(proyecto_id, moneda): total} que el periodo cerrado aporta como gasto de cada proyecto.
    El base de cada trabajador se reparte según la asistencia; su ajuste (+/-) va al proyecto
    donde generó más. Suma exactamente el total de las líneas."""
    by_emp = _amounts_by_project(period)
    totals: dict = defaultdict(lambda: Decimal("0"))
    for line in period.lines.select_related("employee"):
        weights = dict(by_emp.get(line.employee_id, {}))
        if not weights:
            # Línea sin asistencia (solo ajuste): proyecto del periodo o el primero asignado al trabajador.
            fallback = period.project_id or (
                line.employee.projects.order_by("name").values_list("pk", flat=True).first()
            )
            if fallback is None:
                raise PayrollError(
                    f"{line.employee.full_name} no tiene asistencia ni proyecto asignado: "
                    "no se puede cargar su pago a ningún proyecto."
                )
            weights = {fallback: Decimal("1")}
        parts = _split_amount(line.base_amount, weights, line.currency)
        main = max(weights, key=lambda k: (weights[k], -k))
        parts[main] = parts.get(main, Decimal("0")) + line.adjustment
        for project_id, amount in parts.items():
            totals[(project_id, line.currency)] += amount
    return totals


def _post_payroll_expenses(period: PayrollPeriod, user) -> int:
    """Registra en Finanzas un gasto de categoría Nómina por proyecto y moneda (fecha = fin del periodo)."""
    from finance.models import ProjectExpense
    from finance.services import record_movement

    created = 0
    for (project_id, currency), amount in sorted(payroll_by_project(period).items()):
        if amount <= 0:
            continue
        record_movement(
            ProjectExpense, user, project_id=project_id, date=period.end_date,
            amount=money(amount, currency),
            currency=currency, category="payroll", payroll_period=period,
            description=f"Nómina {period.start_date:%d/%m/%Y} – {period.end_date:%d/%m/%Y}",
        )
        created += 1
    return created


@transaction.atomic
def close_period(period: PayrollPeriod, user) -> PayrollPeriod:
    """Cierra el periodo (queda inmutable) y registra el gasto de nómina en Finanzas por proyecto.
    Solo el Administrador puede reabrirlo (ver `reopen_period`)."""
    _ensure_open(period)
    from finance.models import ProjectExpense

    ProjectExpense.objects.filter(payroll_period=period).delete()  # por si quedó algo de un cierre anterior
    posted = _post_payroll_expenses(period, user)
    period.status = STATUS_CLOSED
    period.closed_at = timezone.now()
    period.closed_by = user
    period.save()
    audit(user, "cerrar", "PayrollPeriod", period.pk, f"{period} · {posted} gasto(s) en Finanzas")
    logger.info("Periodo cerrado: periodo=%s usuario=%s gastos=%s", period.pk, user, posted)
    return period


@transaction.atomic
def reopen_period(period: PayrollPeriod, user) -> PayrollPeriod:
    """Reabre un periodo cerrado por error: elimina los gastos que generó el cierre (quedan en la
    bitácora) para que, al cerrar de nuevo, se registren con las cifras corregidas."""
    if period.is_open:
        raise PayrollError("El periodo ya está abierto.")
    from finance.models import ProjectExpense

    removed = list(ProjectExpense.objects.filter(payroll_period=period).values_list("project_id", "currency", "amount"))
    ProjectExpense.objects.filter(payroll_period=period).delete()
    period.status = STATUS_OPEN
    period.closed_at = None
    period.closed_by = None
    period.save()
    detail = "; ".join(f"proyecto {p} {c} {a}" for p, c, a in removed) or "sin gastos"
    audit(user, "reabrir", "PayrollPeriod", period.pk, f"{period} · gastos eliminados: {detail}")
    logger.warning("Periodo reabierto: periodo=%s usuario=%s gastos_eliminados=%s", period.pk, user, len(removed))
    return period
