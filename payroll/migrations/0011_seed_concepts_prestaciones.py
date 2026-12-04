"""Conceptos de las prestaciones que ahora se liquidan y se pagan.

Van con las partidas del devengado y después de ellas: en un desprendible de
prima o en una liquidación definitiva son lo único que aparece, y en el orden en
que se explican.
"""
from django.db import migrations

EARNING = "earning"

CONCEPTOS = [
    ("prima_servicios", "Prima de servicios", EARNING, 210),
    ("cesantias", "Cesantías", EARNING, 220),
    ("intereses_cesantias", "Intereses de cesantías", EARNING, 230),
    ("vacaciones_compensadas", "Vacaciones compensadas en dinero", EARNING, 240),
]


def cargar(apps, schema_editor):
    PayrollConcept = apps.get_model("payroll", "PayrollConcept")
    for code, name, kind, sort_order in CONCEPTOS:
        PayrollConcept.objects.update_or_create(
            code=code,
            defaults={"name": name, "kind": kind, "country": "CO", "sort_order": sort_order},
        )


def borrar(apps, schema_editor):
    PayrollConcept = apps.get_model("payroll", "PayrollConcept")
    PayrollConcept.objects.filter(code__in=[c[0] for c in CONCEPTOS]).delete()


class Migration(migrations.Migration):

    dependencies = [("payroll", "0010_prestaciones")]

    operations = [migrations.RunPython(cargar, borrar)]
