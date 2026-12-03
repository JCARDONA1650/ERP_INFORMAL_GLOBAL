"""Asigna a una empresa todos los datos que existían antes de la multiempresa.

La aplicación nació para un solo cliente: sus tablas no tenían columna de empresa.
Esta migración crea la empresa inicial y le asigna todo lo que ya estaba guardado,
de modo que una base en producción pueda migrar sin perder ni mezclar nada.

El nombre, el slug y el país de esa empresa se pueden fijar por entorno antes de
migrar (útil al migrar una base real):

    INITIAL_COMPANY_NAME="AmbuGroup LLC"
    INITIAL_COMPANY_SLUG="ambugroup"
    INITIAL_COMPANY_COUNTRY="US"

Si no hay datos previos no se crea nada: una base nueva arranca vacía.
"""
import os

from django.db import migrations

# (app, Modelo) de todo lo que pasa a pertenecer a una empresa.
TENANT_MODELS = [
    ("workers", "Employee"),
    ("workers", "RateHistory"),
    ("projects", "Project"),
    ("projects", "ProjectSite"),
    ("attendance", "ProjectLunchRule"),
    ("attendance", "Attendance"),
    ("attendance", "AttendanceScan"),
    ("payroll", "PayrollPeriod"),
    ("payroll", "PayrollLine"),
    ("finance", "ProjectIncome"),
    ("finance", "ProjectExpense"),
    ("accounts", "AuditLog"),
]

COUNTRY_DEFAULTS = {
    "CO": ("COP", "America/Bogota", "es"),
    "US": ("USD", "America/New_York", "en"),
}

ROLE_NAMES = ("Administrador", "RRHH", "Supervisor")


def has_legacy_data(apps) -> bool:
    for app_label, model_name in TENANT_MODELS:
        if apps.get_model(app_label, model_name).objects.exists():
            return True
    return False


def forwards(apps, schema_editor):
    Company = apps.get_model("tenants", "Company")
    Membership = apps.get_model("tenants", "Membership")
    User = apps.get_model("auth", "User")

    if Company.objects.exists() or not has_legacy_data(apps):
        return

    country = os.getenv("INITIAL_COMPANY_COUNTRY", "US").upper()
    currency, tz, language = COUNTRY_DEFAULTS.get(country, COUNTRY_DEFAULTS["US"])
    company = Company.objects.create(
        name=os.getenv("INITIAL_COMPANY_NAME", "Empresa principal"),
        slug=os.getenv("INITIAL_COMPANY_SLUG", "principal"),
        country=country,
        currency=currency,
        timezone=tz,
        language=language,
        active=True,
    )

    for app_label, model_name in TENANT_MODELS:
        apps.get_model(app_label, model_name).objects.filter(company__isnull=True).update(
            company=company
        )

    # Los roles vivían en grupos de Django, que son globales. Pasan a ser membresías
    # de la empresa inicial; los grupos se conservan pero dejan de usarse.
    for user in User.objects.filter(groups__name__in=ROLE_NAMES).distinct():
        role = next(
            (name for name in ROLE_NAMES if user.groups.filter(name=name).exists()), None
        )
        if role:
            Membership.objects.get_or_create(
                user=user, company=company, defaults={"role": role, "active": True}
            )


def backwards(apps, schema_editor):
    """Deshace la asignación; no borra la empresa para no perder sus membresías."""
    for app_label, model_name in TENANT_MODELS:
        apps.get_model(app_label, model_name).objects.update(company=None)


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0001_initial"),
        ("accounts", "0004_auditlog_company_and_more"),
        ("workers", "0002_employee_company_ratehistory_company_and_more"),
        ("projects", "0006_project_company_projectsite_company_and_more"),
        ("attendance", "0003_attendance_company_attendancescan_company_and_more"),
        ("payroll", "0002_remove_payrollperiod_uniq_period_project_and_more"),
        ("finance", "0003_projectexpense_company_projectincome_company"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
