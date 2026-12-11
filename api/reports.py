import zipfile
from datetime import date, timedelta
from io import BytesIO

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.views import APIView

from accounts.roles import ADMINISTRADOR, RRHH, user_has_role
from accounts.services import audit
from finance.services import expenses_by_category, project_summary
from payroll.models import PayrollLine, PayrollPeriod
from workers.models import Employee
from projects.models import Project
from projects.services import projects_for
from reports.exports import (
    LedgerTooLarge,
    Table,
    attendance_table,
    benefits_table,
    employment_certificate,
    finance_ledger_table,
    finance_table,
    payroll_table,
    to_letter_pdf,
    to_pdf,
    to_xlsx,
)
from reports.payslip import payslip_for, to_payslip_pdf
from reports.services import attendance_rows, benefits_balance_rows

from .attendance import IsStaffRole
from .permissions import IsAdministrador, IsBackoffice

MAX_RANGE_DAYS = 366
# Cada desprendible es un PDF propio y cada uno vuelve a llevar el logo dentro:
# un lote de quinientos no es una descarga, es una petición que se cae a la
# mitad y deja al usuario sin saber qué pasó.
MAX_DESPRENDIBLES = 200
CONTENT_TYPES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


def _file_response(table: Table, fmt: str) -> HttpResponse:
    if fmt not in CONTENT_TYPES:
        raise serializers.ValidationError({"detail": "Formato no soportado. Usa xlsx o pdf."})
    content = to_xlsx(table) if fmt == "xlsx" else to_pdf(table)
    response = HttpResponse(content, content_type=CONTENT_TYPES[fmt])
    response["Content-Disposition"] = f'attachment; filename="{table.filename}.{fmt}"'
    response["Cache-Control"] = "no-store"  # contiene datos de personal y de dinero
    return response


def _parse_date(request, name, required=True):
    raw = request.query_params.get(name)
    if not raw:
        if required:
            raise serializers.ValidationError({"detail": f"{name} es obligatorio (AAAA-MM-DD)."})
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise serializers.ValidationError({"detail": f"{name} debe tener formato AAAA-MM-DD."}) from exc


class PayrollReportView(APIView):
    permission_classes = [IsBackoffice]

    def get(self, request, pk, fmt):
        period = get_object_or_404(PayrollPeriod.objects.select_related("project"), pk=pk)
        response = _file_response(payroll_table(period), fmt)
        audit(request.user, "exportar", "PayrollPeriod", period.pk, f"nómina {fmt}")
        return response


class PayslipView(APIView):
    """El desprendible de **un** trabajador, en PDF.

    El reporte de nómina lleva a todo el mundo y por eso no se le puede
    entregar a nadie. Esto es la hoja que sí se entrega: lo que se le pagó a
    una persona, de dónde sale y con la firma de la empresa.

    Va por línea y no por periodo + trabajador porque la línea ya es la pareja
    de los dos, y el filtro de empresa la alcanza igual.
    """

    permission_classes = [IsBackoffice]

    def get(self, request, pk):
        line = get_object_or_404(
            PayrollLine.objects.select_related("employee", "period", "period__project"), pk=pk
        )
        slip = payslip_for(line)
        response = HttpResponse(to_payslip_pdf(slip), content_type=CONTENT_TYPES["pdf"])
        response["Content-Disposition"] = f'attachment; filename="{slip.filename}.pdf"'
        response["Cache-Control"] = "no-store"  # es el sueldo de una persona
        audit(
            request.user, "exportar", "PayrollLine", line.pk,
            f"desprendible · {line.employee.full_name}",
        )
        return response


class PayslipBundleView(APIView):
    """Todos los desprendibles del periodo, cada uno en su PDF, dentro de un ZIP.

    Un solo PDF con las treinta hojas se imprimiría de una vez, pero sería otra
    vez el archivo que esto viene a evitar: uno que lleva el sueldo de todos y
    que no se le puede reenviar a nadie. Separados, a cada quien se le manda el
    suyo.
    """

    permission_classes = [IsBackoffice]

    def get(self, request, pk):
        period = get_object_or_404(PayrollPeriod.objects.select_related("project"), pk=pk)
        lines = list(
            period.lines.select_related("employee", "period", "period__project").order_by(
                "employee__full_name"
            )
        )
        if not lines:
            raise serializers.ValidationError(
                {"detail": "El periodo no tiene líneas todavía. Recalcula desde asistencia."}
            )
        if len(lines) > MAX_DESPRENDIBLES:
            raise serializers.ValidationError(
                {
                    "detail": (
                        f"El periodo tiene {len(lines)} trabajadores y el máximo por lote "
                        f"son {MAX_DESPRENDIBLES}. Bájalos uno a uno desde la tabla."
                    )
                }
            )

        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
            usados: set[str] = set()
            for line in lines:
                slip = payslip_for(line)
                nombre = f"{slip.filename}.pdf"
                # Dos trabajadores que se llaman igual dan el mismo nombre de
                # archivo, y uno se comería al otro sin avisar.
                repetido = 2
                while nombre in usados:
                    nombre = f"{slip.filename}_{repetido}.pdf"
                    repetido += 1
                usados.add(nombre)
                zip_file.writestr(nombre, to_payslip_pdf(slip))

        archivo = f"desprendibles_{period.start_date:%Y%m%d}_{period.end_date:%Y%m%d}.zip"
        response = HttpResponse(buffer.getvalue(), content_type="application/zip")
        response["Content-Disposition"] = f'attachment; filename="{archivo}"'
        response["Cache-Control"] = "no-store"  # son los sueldos de la obra entera
        audit(
            request.user, "exportar", "PayrollPeriod", period.pk,
            f"desprendibles en lote · {len(lines)} trabajadores",
        )
        return response


class AttendanceReportView(APIView):
    """Backoffice: todo. Supervisor: solo sus proyectos."""

    permission_classes = [IsStaffRole]

    def get(self, request, fmt):
        date_from, date_to = _parse_date(request, "date_from"), _parse_date(request, "date_to")
        if date_to < date_from:
            raise serializers.ValidationError({"detail": "date_to no puede ser menor que date_from."})
        if date_to - date_from > timedelta(days=MAX_RANGE_DAYS):
            raise serializers.ValidationError({"detail": f"El rango máximo es de {MAX_RANGE_DAYS} días."})

        project = employee = None
        if raw := request.query_params.get("project"):
            project = raw if raw.isdigit() else None
            if project is None:
                raise serializers.ValidationError({"detail": "project debe ser un número."})
        if raw := request.query_params.get("employee"):
            if not raw.isdigit():
                raise serializers.ValidationError({"detail": "employee debe ser un número."})
            employee = raw

        scope = None if user_has_role(request.user, ADMINISTRADOR, RRHH) else projects_for(request.user)
        rows = attendance_rows(
            date_from, date_to, project=project, employee=employee, projects=scope
        )
        response = _file_response(attendance_table(rows, date_from, date_to), fmt)
        audit(request.user, "exportar", "Attendance", "", f"asistencia {fmt} {date_from}..{date_to}")
        return response


class BenefitsReportView(APIView):
    """Lo provisionado frente a lo liquidado, por trabajador y prestación."""

    permission_classes = [IsBackoffice]

    def get(self, request, fmt):
        date_from, date_to = _parse_date(request, "date_from"), _parse_date(request, "date_to")
        if date_to < date_from:
            raise serializers.ValidationError({"detail": "date_to no puede ser menor que date_from."})
        if date_to - date_from > timedelta(days=MAX_RANGE_DAYS):
            raise serializers.ValidationError({"detail": f"El rango máximo es de {MAX_RANGE_DAYS} días."})

        employee = None
        if raw := request.query_params.get("employee"):
            if not raw.isdigit():
                raise serializers.ValidationError({"detail": "employee debe ser un número."})
            employee = get_object_or_404(Employee.objects, pk=raw)

        rows = benefits_balance_rows(date_from, date_to, employee=employee)
        response = _file_response(benefits_table(rows, date_from, date_to), fmt)
        audit(
            request.user, "exportar", "PayrollPeriod", "",
            f"prestaciones {fmt} {date_from}..{date_to}",
        )
        return response


class EmploymentCertificateView(APIView):
    """Certificación laboral de un trabajador, en PDF.

    El salario solo sale si se pide: no toda certificación lo lleva, y la
    diferencia la decide quien la solicita, no el sistema.
    """

    permission_classes = [IsBackoffice]

    def get(self, request, pk):
        employee = get_object_or_404(Employee.objects, pk=pk)
        con_salario = request.query_params.get("salary") in ("1", "true", "si", "sí")
        carta = employment_certificate(employee, include_salary=con_salario)
        response = HttpResponse(to_letter_pdf(carta), content_type=CONTENT_TYPES["pdf"])
        response["Content-Disposition"] = f'attachment; filename="{carta.filename}.pdf"'
        response["Cache-Control"] = "no-store"
        audit(
            request.user, "exportar", "Employee", employee.pk,
            f"certificación laboral{' con salario' if con_salario else ''}",
        )
        return response


class FinanceReportView(APIView):
    permission_classes = [IsAdministrador]

    def get(self, request, pk, fmt):
        project = get_object_or_404(Project, pk=pk)
        date_from = _parse_date(request, "date_from", required=False)
        date_to = _parse_date(request, "date_to", required=False)
        table = finance_table(
            project,
            project_summary(project, date_from, date_to),
            expenses_by_category(project, date_from, date_to),
            date_from,
            date_to,
        )
        response = _file_response(table, fmt)
        audit(request.user, "exportar", "Project", project.pk, f"finanzas {fmt}")
        return response


class FinanceLedgerReportView(APIView):
    """Registro global de ingresos y gastos (todos los proyectos o `?project=`), con fechas opcionales."""

    permission_classes = [IsAdministrador]

    def get(self, request, fmt):
        project = None
        if raw := request.query_params.get("project"):
            if not raw.isdigit():
                raise serializers.ValidationError({"detail": "project debe ser un número."})
            project = get_object_or_404(Project, pk=int(raw))
        date_from = _parse_date(request, "date_from", required=False)
        date_to = _parse_date(request, "date_to", required=False)
        if date_from and date_to and date_from > date_to:
            raise serializers.ValidationError({"detail": "La fecha inicial no puede ser mayor que la final."})
        try:
            table = finance_ledger_table(project, date_from, date_to)
        except LedgerTooLarge as exc:
            raise serializers.ValidationError({"detail": str(exc)}) from exc
        response = _file_response(table, fmt)
        audit(request.user, "exportar", "Project", project.pk if project else "", f"registro financiero {fmt}")
        return response
