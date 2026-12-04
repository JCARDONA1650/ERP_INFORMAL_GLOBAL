"""Catálogo inicial de conceptos de nómina.

Va en una migración y no en un comando porque el cálculo los necesita siempre:
una instalación sin ellos no podría guardar el detalle de ninguna línea. Los
conceptos propios de la nómina colombiana se añaden en su fase.
"""
from django.db import migrations

CONCEPTOS = [
    ("regular_hours", "Horas ordinarias", "earning", "ALL", 10),
    ("overtime_hours", "Horas extra", "earning", "US", 20),
    ("daily_rate", "Pago por día", "earning", "ALL", 30),
]


def cargar(apps, schema_editor):
    PayrollConcept = apps.get_model("payroll", "PayrollConcept")
    for code, name, kind, country, sort_order in CONCEPTOS:
        PayrollConcept.objects.update_or_create(
            code=code,
            defaults={"name": name, "kind": kind, "country": country, "sort_order": sort_order},
        )


def borrar(apps, schema_editor):
    PayrollConcept = apps.get_model("payroll", "PayrollConcept")
    PayrollConcept.objects.filter(code__in=[c[0] for c in CONCEPTOS]).delete()


class Migration(migrations.Migration):

    dependencies = [("payroll", "0005_payrollconcept_payrollline_warnings_and_more")]

    operations = [migrations.RunPython(cargar, borrar)]
