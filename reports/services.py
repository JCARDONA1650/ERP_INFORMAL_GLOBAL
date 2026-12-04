"""Datos de reportes (asistencia y nómina). Solo construyen estructuras; la
presentación y exportación (Excel/PDF) se agregan en la capa de API."""
from collections import defaultdict
from decimal import Decimal

from django.db.models import Sum

from attendance.models import Attendance
from attendance.services import lunch_from_map, lunch_minutes_map, net_worked_minutes


def attendance_rows(date_from, date_to, project=None, employee=None, projects=None) -> list[dict]:
    """Jornadas del rango con minutos netos. Consultas constantes (sin N+1)."""
    qs = Attendance.objects.select_related("project", "employee").filter(
        date__range=(date_from, date_to)
    )
    if project:
        qs = qs.filter(project=project)
    if employee:
        qs = qs.filter(employee=employee)
    if projects is not None:  # restringe a un conjunto (p. ej. proyectos de un supervisor)
        qs = qs.filter(project__in=projects)

    lunch = lunch_minutes_map()
    rows = []
    for a in qs.order_by("date", "project__name", "employee__full_name"):
        rule = lunch_from_map(lunch, a.project_id, a.date)
        rows.append({
            "date": a.date,
            "project": a.project.name,
            "employee": a.employee.full_name,
            "check_in": a.check_in,
            "check_out": a.check_out,
            "minutes": net_worked_minutes(a, lunch_minutes=rule),
            "in_zone": a.in_zone,
            "needs_review": a.needs_review,
            "manual": a.manual_minutes is not None,
        })
    return rows


def attendance_totals(rows: list[dict]) -> dict:
    """Minutos totales por trabajador y jornadas pendientes de revisión."""
    per_employee = defaultdict(int)
    for r in rows:
        per_employee[r["employee"]] += r["minutes"]
    return {
        "minutes_by_employee": dict(per_employee),
        "total_minutes": sum(per_employee.values()),
        "pending_review": sum(1 for r in rows if r["needs_review"]),
    }


def payroll_rows(period) -> list[dict]:
    return [
        {
            "employee": line.employee.full_name,
            "document_id": line.employee.document_id,
            "hours": line.hours_hhmm,
            "days": line.days,
            "hourly_rate": line.hourly_rate,
            "currency": line.currency,
            "base_amount": line.base_amount,
            "adjustment": line.adjustment,
            "notes": line.notes,
            "total": line.total,
        }
        for line in period.lines.select_related("employee")
    ]


def payroll_totals(rows: list[dict]) -> dict:
    """Total a pagar por moneda (sin conversión)."""
    totals = defaultdict(lambda: Decimal("0.00"))
    for r in rows:
        totals[r["currency"]] += r["total"]
    return dict(totals)


# ───────────────── prestaciones: lo provisionado frente a lo pagado ─────────────────

# Cada prestación se provisiona mes a mes y se paga de una vez. Esto empareja
# las dos cosas para que se puedan comparar: si no cuadran, o falta liquidar, o
# el porcentaje provisionado no es el que manda la ley.
PRESTACIONES = [
    ("Prima de servicios", "prov_prima", ["prima_servicios"]),
    ("Cesantías", "prov_cesantias", ["cesantias"]),
    ("Intereses de cesantías", "prov_intereses_cesantias", ["intereses_cesantias"]),
    (
        "Vacaciones",
        "prov_vacaciones",
        ["vacaciones_compensadas", "vacaciones_disfrutadas"],
    ),
]


def benefits_balance_rows(date_from, date_to, employee=None) -> list[dict]:
    """Por trabajador y prestación: cuánto se provisionó y cuánto se liquidó.

    Se miran los periodos que caben enteros dentro del rango, de cualquier modo
    de liquidación: la provisión viene de la nómina mensual y el pago, de la
    liquidación de la prestación.
    """
    from payroll.models import PayrollLineConcept, PayrollPeriod

    codigos = {c for _, prov, pagos in PRESTACIONES for c in [prov, *pagos]}
    # `PayrollPeriod.objects` ya filtra por empresa activa: la consulta hereda
    # ese filtro y no hay forma de ver cifras de otra empresa.
    periodos = PayrollPeriod.objects.filter(start_date__gte=date_from, end_date__lte=date_to)
    consulta = PayrollLineConcept.objects.filter(
        line__period__in=periodos, concept__code__in=codigos
    )
    if employee is not None:
        consulta = consulta.filter(line__employee=employee)

    acumulado: dict[tuple, dict] = defaultdict(lambda: defaultdict(lambda: Decimal("0.00")))
    for fila in consulta.values(
        "line__employee_id",
        "line__employee__full_name",
        "line__employee__document_id",
        "line__currency",
        "concept__code",
    ).annotate(total=Sum("amount")):
        clave = (
            fila["line__employee__full_name"],
            fila["line__employee__document_id"] or "",
            fila["line__currency"],
        )
        acumulado[clave][fila["concept__code"]] += fila["total"]

    filas = []
    for (nombre, documento, moneda), montos in sorted(acumulado.items()):
        for etiqueta, provision, pagos in PRESTACIONES:
            provisionado = montos.get(provision, Decimal("0.00"))
            liquidado = sum((montos.get(c, Decimal("0.00")) for c in pagos), Decimal("0.00"))
            if not provisionado and not liquidado:
                continue
            filas.append({
                "employee": nombre,
                "document_id": documento,
                "benefit": etiqueta,
                "accrued": provisionado,
                "settled": liquidado,
                "difference": provisionado - liquidado,
                "currency": moneda,
            })
    return filas


def benefits_balance_totals(rows: list[dict]) -> dict:
    """{(prestación, moneda): (provisionado, liquidado)}."""
    totales: dict[tuple, list] = defaultdict(lambda: [Decimal("0.00"), Decimal("0.00")])
    for r in rows:
        bucket = totales[(r["benefit"], r["currency"])]
        bucket[0] += r["accrued"]
        bucket[1] += r["settled"]
    return {k: tuple(v) for k, v in totales.items()}
