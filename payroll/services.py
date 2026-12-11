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
    REGIMENES_PRESTACIONES,
    regimenes_en_conflicto,
    STATUS_CLOSED,
    STATUS_OPEN,
    PayrollConcept,
    PayrollLine,
    PayrollLineConcept,
    PayrollPeriod,
)
from .regimes import get_regime

logger = logging.getLogger(__name__)


class BelowMinimumWage(Exception):
    """Hay contratos por debajo del mínimo legal y nadie lo ha confirmado."""

    def __init__(self, nombres: list[str]):
        self.nombres = nombres
        super().__init__(
            f"{len(nombres)} trabajador(es) con salario por debajo del mínimo legal: "
            f"{', '.join(nombres)}. Solo es válido en contratos de tiempo parcial. "
            "Revísalo o confirma que es correcto para poder cerrar."
        )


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


def _write_concepts(line: PayrollLine, partidas, catalogo: dict) -> dict:
    """Guarda el detalle del cálculo y devuelve los totales por tipo de partida.

    Los totales de la línea se arman sumando el detalle **ya redondeado**, no al
    revés: así lo que se guarda como total es exactamente lo que suman las
    partidas que lo explican, sin cuadres posteriores.
    """
    line.concepts.all().delete()
    totales: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    if not partidas:
        return totales

    filas = []
    for partida in partidas:
        concepto = catalogo.get(partida.code)
        if concepto is None:
            continue
        importe = money(partida.amount, line.currency)
        totales[concepto.kind] += importe
        filas.append(
            PayrollLineConcept(
                line=line,
                concept=concepto,
                quantity=partida.quantity.quantize(Decimal("0.0001")),
                rate=money(partida.rate, line.currency),
                amount=importe,
                detail=partida.detail,
            )
        )
    PayrollLineConcept.objects.bulk_create(filas)
    return totales


@transaction.atomic
def recalculate_period(period: PayrollPeriod, user=None) -> PayrollPeriod:
    """Recalcula las líneas del periodo desde la asistencia, según su régimen.

    El régimen decide cómo se convierte el tiempo en dinero; esto escribe el
    resultado. Se conservan los ajustes ya hechos: una línea sin asistencia pero
    con ajuste se deja en cero base para no perderlo.
    """
    _ensure_open(period)
    # El cálculo se hace con el reloj de la empresa. En una petición lo activa el
    # middleware, pero un comando o una tarea programada no pasan por ahí, y una
    # hora nocturna de Bogotá clasificada en UTC se paga mal.
    zona = period.company.timezone or timezone.get_current_timezone()
    with timezone.override(zona):
        return _recalculate(period, user)


def _recalculate(period: PayrollPeriod, user) -> PayrollPeriod:
    regimen = get_regime(period.regime)
    # Una prestación se calcula sobre el tiempo vinculado, no sobre marcaciones:
    # recorrer un semestre de asistencia para eso sería trabajo en balde.
    asistencia = list(_attendances_for(period)) if regimen.uses_attendance else []
    resultados = regimen.compute(period, asistencia)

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
        line.warnings = list(resultado.warnings)
        line.below_minimum = bool(resultado.below_minimum)
        line.save()

        totales = _write_concepts(line, resultado.concepts, catalogo)
        if totales:
            _aplicar_totales(line, totales)

    audit(
        user, "recalcular", "PayrollPeriod", period.pk,
        f"{len(resultados)} trabajadores · régimen {period.regime}",
    )
    logger.info(
        "Nómina recalculada: periodo=%s regimen=%s trabajadores=%s",
        period.pk, period.regime, len(resultados),
    )
    return period


def cruces_de_periodo(period: PayrollPeriod, employee_ids) -> dict[int, str]:
    """Quién de esta liquidación está también en otra que se cruza con ella.

    Crear dos que se pisen y cubran a la misma gente ya no se puede, pero dos
    obras distintas sí se liquidan por separado a propósito, y un trabajador
    puede estar en las dos. Entonces cada una le paga la prestación entera y
    quedan dos papeles diciendo que se le pagó. No se bloquea —el caso es
    legítimo y quien liquida decide— pero no puede pasar en silencio.

    **Se consulta al mostrar el periodo, no al calcularlo, y a propósito.**
    Esto no es un resultado del cálculo: es una relación entre dos periodos,
    y cambia cuando aparece o desaparece el otro. Guardado en la línea se
    quedaba congelado, y el aviso solo salía en el que se recalculara después:
    quien cerrara el primero sin volver a recalcularlo no lo veía nunca.
    """
    # Solo en las prestaciones. La nómina por asistencia de dos obras no paga
    # dos veces: cada una paga sus propias marcaciones, y avisar ahí sería
    # alarmar por lo normal. La prestación, en cambio, se paga por el tiempo
    # vinculado, y ese es el mismo en las dos.
    employee_ids = set(employee_ids)
    if not employee_ids or period.regime not in REGIMENES_PRESTACIONES:
        return {}
    otros = (
        PayrollPeriod.all_objects.filter(
            company=period.company,
            regime__in=regimenes_en_conflicto(period.regime),
            start_date__lte=period.end_date,
            end_date__gte=period.start_date,
        )
        .exclude(pk=period.pk)
        .select_related("project")
    )
    avisos: dict[int, str] = {}
    for otro in otros:
        alcance = f"la obra «{otro.project.name}»" if otro.project_id else "todos los proyectos"
        texto = (
            f"También está en la liquidación del {otro.start_date:%d/%m/%Y} al "
            f"{otro.end_date:%d/%m/%Y} para {alcance}, que se cruza con esta: "
            "revisa que no se le pague dos veces lo mismo."
        )
        for emp_id in _a_quien_cubre(otro, employee_ids):
            avisos.setdefault(emp_id, texto)
    return avisos


def _a_quien_cubre(otro: PayrollPeriod, employee_ids: set) -> set:
    """A quién de los nuestros alcanza el otro periodo.

    Mientras tenga líneas, son las suyas. Sin recalcular todavía no tiene
    ninguna, y mirar solo ahí dejaba sin aviso el caso más fácil de que se
    escape: la liquidación recién creada, que aún no ha pagado nada pero va a
    cubrir a la misma gente en cuanto alguien pulse «Recalcular». Entonces se
    mira su alcance: todos, o los de su obra.
    """
    suyos = set(otro.lines.values_list("employee_id", flat=True))
    if suyos:
        return suyos & employee_ids
    if otro.project_id is None:
        return set(employee_ids)
    from workers.models import Employee

    return set(
        Employee.all_objects.filter(
            pk__in=employee_ids, projects=otro.project_id
        ).values_list("pk", flat=True)
    )


def _aplicar_totales(line: PayrollLine, totales: dict) -> None:
    """Pasa a la línea lo que suman sus partidas, separado por tipo."""
    line.earnings_amount = totales.get(PayrollConcept.EARNING, Decimal("0.00"))
    line.deductions_amount = totales.get(PayrollConcept.DEDUCTION, Decimal("0.00"))
    line.employer_amount = totales.get(PayrollConcept.EMPLOYER, Decimal("0.00"))
    line.provisions_amount = totales.get(PayrollConcept.PROVISION, Decimal("0.00"))

    neto = line.earnings_amount - line.deductions_amount
    if neto < 0:
        # No debería pasar; si pasa, se deja en cero y se dice, en vez de guardar
        # un pago negativo que nadie sabría interpretar.
        line.warnings = [
            *line.warnings,
            "Las deducciones superan lo devengado: el neto quedó en cero. Revísalo.",
        ]
        neto = Decimal("0.00")
    line.base_amount = neto
    line.save(
        update_fields=[
            "earnings_amount", "deductions_amount", "employer_amount",
            "provisions_amount", "base_amount", "warnings", "below_minimum",
        ]
    )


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
    """{(proyecto_id, moneda): total} que el periodo cerrado aporta como gasto de cada obra.

    Lo que se reparte es **lo que le cuesta a la empresa**: el devengado más los
    aportes y las provisiones. En los regímenes sin aportes coincide con lo que se
    paga, así que el gasto no cambia para ellos; en la nómina colombiana sí, y
    tiene que ser así: lo que sale de caja por un trabajador no es su neto.
    """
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
        # El ajuste no se reparte: va entero a la obra donde la persona más
        # trabajó, como estaba decidido. Lo que se reparte es el costo sin él.
        parts = _split_amount(line.employer_cost - line.adjustment, weights, line.currency)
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
def close_period(period: PayrollPeriod, user, allow_below_minimum: bool = False) -> PayrollPeriod:
    """Cierra el periodo (queda inmutable) y registra el gasto de nómina en Finanzas por proyecto.
    Solo el Administrador puede reabrirlo (ver `reopen_period`).

    Si alguien quedó por debajo del salario mínimo, no se cierra sin que lo
    confirmen: un periodo cerrado es inmutable y se convierte en el papel que
    dice lo que se pagó. Que el aviso esté en el desprendible no basta.
    """
    _ensure_open(period)

    bajos = list(
        period.lines.filter(below_minimum=True)
        .select_related("employee")
        .values_list("employee__full_name", flat=True)
    )
    if bajos and not allow_below_minimum:
        raise BelowMinimumWage(bajos)
    from finance.models import ProjectExpense

    ProjectExpense.objects.filter(payroll_period=period).delete()  # por si quedó algo de un cierre anterior
    # Una prima no vuelve a cargarse a la obra: su costo ya entró mes a mes como
    # provisión y cargarlo otra vez lo contaría dos veces. Se puede forzar al
    # crear el periodo, para quien nunca provisionó.
    posted = _post_payroll_expenses(period, user) if period.charges_finance else 0
    period.status = STATUS_CLOSED
    period.closed_at = timezone.now()
    period.closed_by = user
    period.save()
    detalle = f"{posted} gasto(s) en Finanzas" if period.charges_finance else "sin cargo a Finanzas"
    audit(user, "cerrar", "PayrollPeriod", period.pk, f"{period} · {detalle}")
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
