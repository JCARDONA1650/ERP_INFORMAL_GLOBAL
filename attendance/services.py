"""Reglas de negocio de asistencia: almuerzo, horas netas y redondeo."""
from datetime import timedelta

from django.utils import timezone

from .models import ProjectLunchRule

LEGACY_LUNCH_MINUTES = 60
LEGACY_LUNCH_THRESHOLD = 300  # bruto > 5 h


def round_punch_to_hour(moment, *, is_exit: bool):
    """Redondea una marcación a la hora en punto más cercana (en hora local).
    En la mitad exacta se favorece al trabajador: el ingreso baja (5:30 → 5:00)
    y la salida sube (6:30 → 7:00). 5:10 → 5:00 y 6:50 → 7:00."""
    local = timezone.localtime(moment)
    base = local.replace(minute=0, second=0, microsecond=0)
    past = (local - base).total_seconds()
    half = 30 * 60
    if past > half or (past == half and is_exit):
        return base + timedelta(hours=1)
    return base


def lunch_minutes_map() -> dict:
    """{(project_id|None, weekday): minutos} de reglas activas, en una sola consulta."""
    return {
        (r.project_id, r.weekday): r.lunch_minutes
        for r in ProjectLunchRule.objects.filter(active=True)
    }


def lunch_from_map(lunch_map: dict, project_id, on_date) -> int:
    """Almuerzo de un día usando el mapa precargado: regla del proyecto > global > 0."""
    wd = on_date.weekday()
    return lunch_map.get((project_id, wd), lunch_map.get((None, wd), 0))


def configured_lunch_minutes(project, on_date) -> int:
    """Almuerzo configurado: regla del proyecto > regla global > 0."""
    rules = ProjectLunchRule.objects.filter(weekday=on_date.weekday(), active=True)
    rule = rules.filter(project=project).first() or rules.filter(project__isnull=True).first()
    return rule.lunch_minutes if rule else 0


def net_worked_minutes(attendance, lunch_minutes=None) -> int:
    """Minutos netos de una jornada.
    1) ajuste manual si existe; 2) sin ingreso/salida => 0;
    3) cada marcación se redondea a la hora más cercana (5:10 → 5:00, 6:50 → 7:00);
    4) descuenta almuerzo configurado; sin regla: L-V descuenta 60 min si bruto > 5 h
    (sábado no descuenta). Se paga hora trabajada × tarifa: no hay horas extra ni recargos.
    `lunch_minutes` permite pasar el almuerzo ya resuelto (reportes masivos sin
    consultar la base por jornada)."""
    if attendance.manual_minutes is not None:
        return int(attendance.manual_minutes)
    if not attendance.check_in or not attendance.check_out:
        return 0

    start = round_punch_to_hour(attendance.check_in, is_exit=False)
    end = round_punch_to_hour(attendance.check_out, is_exit=True)
    gross = max(0, int((end - start).total_seconds() // 60))
    lunch = (
        lunch_minutes if lunch_minutes is not None
        else configured_lunch_minutes(attendance.project, attendance.date)
    )
    if lunch > 0:
        gross -= lunch
    elif attendance.date.weekday() != 5 and gross > LEGACY_LUNCH_THRESHOLD:
        gross -= LEGACY_LUNCH_MINUTES
    return max(0, gross)


# ───────────────── Registro de marcaciones ─────────────────
import logging
import uuid as uuid_lib
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from django.db import models, transaction

from projects.models import POLICY_BLOCK
from projects.services import distance_to_site_m, is_in_zone

from .models import Attendance, AttendanceScan

logger = logging.getLogger(__name__)


def _coord(value):
    """Normaliza una coordenada GPS a 6 decimales (el GPS entrega más precisión)."""
    if value in (None, ""):
        return None
    return Decimal(str(value)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


class ScanError(Exception):
    """Marcación no permitida (p. ej. salida sin ingreso, trabajador inactivo)."""


@dataclass
class ScanResult:
    attendance: Attendance
    duplicate: bool
    message: str
    in_zone: bool | None


@transaction.atomic
def register_scan(
    project,
    employee,
    action: str,
    *,
    source: str = "qr",
    device_ts=None,
    client_uuid=None,
    latitude=None,
    longitude=None,
    device_name: str = "",
    verification_reference: str = "",
    photo=None,
) -> ScanResult:
    """Registra un ingreso ('in') o salida ('out').

    - Idempotente por `client_uuid` (reintentos offline no duplican).
    - Fuera de zona: según `site.out_of_zone_policy` se rechaza (block, por defecto)
      o se acepta y marca la jornada `needs_review` (review).
    - Salida sin ingreso previo => ScanError.
    """
    if action not in ("in", "out"):
        raise ScanError("Acción inválida.")
    if not employee.active:
        raise ScanError("El trabajador está inactivo.")

    client_uuid = client_uuid or uuid_lib.uuid4()
    now = timezone.now()
    today = timezone.localdate(now)

    existing = AttendanceScan.objects.filter(client_uuid=client_uuid).first()
    if existing:
        att = Attendance.objects.filter(
            project=project, employee=employee, date=today
        ).first()
        return ScanResult(att, True, "Marcación ya registrada.", existing.in_zone)

    latitude, longitude = _coord(latitude), _coord(longitude)
    in_zone = is_in_zone(project, latitude, longitude)

    # Política del proyecto: con "block" solo se acepta una marcación verificada dentro de la zona.
    site = getattr(project, "site", None)
    if site is not None and site.out_of_zone_policy == POLICY_BLOCK and in_zone is not True:
        if in_zone is None:
            raise ScanError(
                "Este proyecto exige ubicación. Activa el GPS y permite el acceso para marcar."
            )
        meters = round(distance_to_site_m(project, latitude, longitude))
        raise ScanError(
            f"Estás fuera de la zona de obra (a {meters} m; el máximo es {site.radius_m} m). "
            "No se registró la marcación."
        )

    project.employees.add(employee)

    AttendanceScan.objects.create(
        client_uuid=client_uuid,
        employee=employee,
        project=project,
        action=action,
        device_ts=device_ts or now,
        source=source,
        device_name=device_name[:100],
        verification_reference=verification_reference[:120],
        latitude=latitude,
        longitude=longitude,
        in_zone=in_zone,
    )

    att, _ = Attendance.objects.select_for_update().get_or_create(
        project=project, employee=employee, date=today
    )
    if photo:
        att.evidence_photo = photo
    if in_zone is not None:
        att.in_zone = in_zone if att.in_zone is not False else False
    if in_zone is False:
        att.needs_review = True
    # Fuera de la jornada del proyecto (día no laboral u horario): no se rechaza, queda para revisión.
    off_schedule = project.outside_schedule(timezone.localtime(now))
    if off_schedule:
        att.needs_review = True

    local = timezone.localtime(now).strftime("%H:%M")

    def _hora(momento) -> str:
        return timezone.localtime(momento).strftime("%H:%M")

    if action == "in":
        if att.check_in is None:
            att.check_in, att.check_in_source = now, source
            msg = f"Ingreso registrado: {employee.full_name} a las {local}."
        else:
            # La hora importa: es lo que deja ver si la marcación buena es la
            # que ya estaba o si alguien marcó por otro.
            msg = f"{employee.full_name} ya tenía ingreso registrado a las {_hora(att.check_in)}."
    else:
        if att.check_in is None:
            raise ScanError("No hay ingreso previo. Primero registra la entrada.")
        if att.check_out is None:
            att.check_out, att.check_out_source = now, source
            att.save()
            m = att.worked_minutes()
            msg = (
                f"Salida registrada: {employee.full_name} a las {local}. "
                f"Tiempo neto trabajado: {m // 60:02d}:{m % 60:02d}."
            )
        else:
            # La jornada ya estaba cerrada: no se toca. Antes se respondía
            # «Salida registrada … a las HH:MM» con la hora de ahora, y el
            # registro seguía con la de antes: el mensaje decía que había
            # pasado algo que no pasó.
            att.save()
            m = att.worked_minutes()
            msg = (
                f"{employee.full_name} ya tenía salida registrada a las {_hora(att.check_out)}. "
                f"Tiempo neto trabajado: {m // 60:02d}:{m % 60:02d}."
            )
    if off_schedule:
        msg += " Quedó fuera de la jornada del proyecto y el supervisor la revisará."
    att.save()
    logger.info(
        "Marcación: proyecto=%s trabajador=%s acción=%s fuente=%s en_zona=%s",
        project.pk, employee.pk, action, source, in_zone,
    )
    return ScanResult(att, False, msg, in_zone)


# ───────────────── Revisión y ajuste manual ─────────────────
from accounts.services import audit  # noqa: E402


class AttendanceLocked(Exception):
    """La jornada pertenece a una nómina cerrada y no admite ajustes."""


@transaction.atomic
def review_attendance(attendance: Attendance, user) -> Attendance:
    """Marca la jornada como revisada, registrando quién y cuándo."""
    attendance.needs_review = False
    attendance.reviewed_by = user
    attendance.reviewed_at = timezone.now()
    attendance.save()
    audit(user, "revisar", "Attendance", attendance.pk, str(attendance))
    return attendance


@transaction.atomic
def adjust_minutes(attendance: Attendance, minutes: int, reason: str, user) -> Attendance:
    """Ajuste manual de minutos netos. Exige motivo y que la nómina no esté cerrada."""
    from payroll.models import STATUS_CLOSED, PayrollPeriod  # import local: evita ciclo

    if not reason or not reason.strip():
        raise ValueError("Todo ajuste manual requiere un motivo.")
    if PayrollPeriod.objects.filter(
        status=STATUS_CLOSED,
        start_date__lte=attendance.date,
        end_date__gte=attendance.date,
    ).filter(models.Q(project__isnull=True) | models.Q(project=attendance.project)).exists():
        raise AttendanceLocked("La jornada pertenece a una nómina cerrada.")

    before = attendance.worked_minutes()
    attendance.manual_minutes = int(minutes)
    attendance.manual_note = reason.strip()
    attendance.save()
    audit(user, "ajustar", "Attendance", attendance.pk, f"{before} -> {minutes} min: {reason.strip()}")
    return attendance
