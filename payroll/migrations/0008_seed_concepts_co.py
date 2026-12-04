"""Conceptos de la nómina formal colombiana.

Cada partida del cálculo tiene su concepto: es lo que convierte un total en un
desprendible que alguien puede revisar línea por línea.

El orden (`sort_order`) es el del desprendible: primero lo que se devenga, luego
lo que se descuenta, después lo que paga la empresa por encima y, al final, lo
que se provisiona.
"""
from django.db import migrations

EARNING, DEDUCTION, EMPLOYER, PROVISION = "earning", "deduction", "employer", "provision"

CONCEPTOS = [
    # ── devengado ──
    ("salario_basico", "Salario básico", EARNING, 100),
    ("auxilio_transporte", "Auxilio de transporte", EARNING, 110),
    ("recargo_nocturno", "Recargo nocturno", EARNING, 120),
    ("recargo_dominical", "Recargo dominical y festivo", EARNING, 130),
    ("hora_extra_diurna", "Hora extra diurna", EARNING, 140),
    ("hora_extra_nocturna", "Hora extra nocturna", EARNING, 150),
    ("hora_extra_dominical_diurna", "Hora extra dominical diurna", EARNING, 160),
    ("hora_extra_dominical_nocturna", "Hora extra dominical nocturna", EARNING, 170),
    ("incapacidad", "Incapacidad", EARNING, 180),
    ("licencia_remunerada", "Licencia remunerada", EARNING, 190),
    ("vacaciones_disfrutadas", "Vacaciones disfrutadas", EARNING, 200),
    # ── deducciones del trabajador ──
    ("salud_empleado", "Salud (trabajador)", DEDUCTION, 300),
    ("pension_empleado", "Pensión (trabajador)", DEDUCTION, 310),
    ("fsp", "Fondo de Solidaridad Pensional", DEDUCTION, 320),
    # ── aportes que paga la empresa ──
    ("salud_empleador", "Salud (empresa)", EMPLOYER, 400),
    ("pension_empleador", "Pensión (empresa)", EMPLOYER, 410),
    ("arl", "ARL", EMPLOYER, 420),
    ("sena", "SENA", EMPLOYER, 430),
    ("icbf", "ICBF", EMPLOYER, 440),
    ("caja_compensacion", "Caja de compensación", EMPLOYER, 450),
    # ── provisiones ──
    ("prov_prima", "Provisión de prima", PROVISION, 500),
    ("prov_cesantias", "Provisión de cesantías", PROVISION, 510),
    ("prov_intereses_cesantias", "Provisión de intereses de cesantías", PROVISION, 520),
    ("prov_vacaciones", "Provisión de vacaciones", PROVISION, 530),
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

    dependencies = [("payroll", "0007_payrollnovelty")]

    operations = [migrations.RunPython(cargar, borrar)]
