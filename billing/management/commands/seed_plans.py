"""Carga el catálogo inicial de planes.

Los límites son los acordados en el plan de trabajo; **los precios quedan en
cero a propósito**: los define el negocio y se cargan desde el panel de Super
Admin, no desde el código. El comando es idempotente: se puede volver a correr.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from billing.models import (
    REGIME_CO_CESANTIAS,
    REGIME_CO_FORMAL,
    REGIME_CO_INTERESES,
    REGIME_CO_LIQUIDACION,
    REGIME_CO_PRIMA,
    REGIME_CO_VACACIONES,
    REGIME_INFORMAL,
    REGIME_US_HOURLY,
    Plan,
)

# Quien liquida nómina legal colombiana también paga prima, cesantías y
# liquidaciones: no tendría sentido venderle lo uno sin lo otro.
PRESTACIONES_CO = [
    REGIME_CO_PRIMA,
    REGIME_CO_CESANTIAS,
    REGIME_CO_INTERESES,
    REGIME_CO_VACACIONES,
    REGIME_CO_LIQUIDACION,
]

PLANES = [
    {
        "code": "co-basico", "name": "Colombia Básico", "country": "CO", "sort_order": 10,
        "description": "Para una constructora pequeña que empieza.",
        "max_projects": 3, "max_supervisors": 3, "max_admins": 1, "max_hr_users": 1,
        "max_employees_total": 75, "max_employees_per_project": 25, "max_payrolls_per_month": 1,
        "allowed_regimes": [REGIME_INFORMAL],
        "features": {"finance": True, "reports_pdf": True},
    },
    {
        "code": "co-empresarial", "name": "Colombia Empresarial", "country": "CO", "sort_order": 20,
        "description": "Varias obras a la vez y nómina legal colombiana.",
        "max_projects": 10, "max_supervisors": 8, "max_admins": 2, "max_hr_users": 2,
        "max_employees_total": 300, "max_employees_per_project": 60, "max_payrolls_per_month": 2,
        "allowed_regimes": [REGIME_INFORMAL, REGIME_CO_FORMAL, *PRESTACIONES_CO],
        "features": {"finance": True, "reports_pdf": True},
    },
    {
        "code": "co-corporativo", "name": "Colombia Corporativo", "country": "CO", "sort_order": 30,
        "description": "Sin tope de obras ni de personal.",
        "max_projects": None, "max_supervisors": None, "max_admins": 5, "max_hr_users": 5,
        "max_employees_total": None, "max_employees_per_project": None, "max_payrolls_per_month": 4,
        "allowed_regimes": [REGIME_INFORMAL, REGIME_CO_FORMAL, *PRESTACIONES_CO],
        "features": {"finance": True, "reports_pdf": True, "api": True},
    },
    {
        "code": "us-basic", "name": "United States Basic", "country": "US", "sort_order": 40,
        "description": "Small crew, one jobsite at a time.",
        "max_projects": 3, "max_supervisors": 3, "max_admins": 1, "max_hr_users": 1,
        "max_employees_total": 75, "max_employees_per_project": 25, "max_payrolls_per_month": 1,
        "allowed_regimes": [REGIME_INFORMAL, REGIME_US_HOURLY],
        "features": {"finance": True, "reports_pdf": True},
    },
    {
        "code": "us-pro", "name": "United States Pro", "country": "US", "sort_order": 50,
        "description": "Several jobsites and twice-monthly payroll.",
        "max_projects": 10, "max_supervisors": 8, "max_admins": 2, "max_hr_users": 2,
        "max_employees_total": 300, "max_employees_per_project": 60, "max_payrolls_per_month": 2,
        "allowed_regimes": [REGIME_INFORMAL, REGIME_US_HOURLY],
        "features": {"finance": True, "reports_pdf": True},
    },
]


class Command(BaseCommand):
    help = "Crea o actualiza el catálogo inicial de planes (sin precios)."

    @transaction.atomic
    def handle(self, *args, **options):
        hablar = options.get("verbosity", 1) >= 1
        for datos in PLANES:
            plan, creado = Plan.objects.update_or_create(
                code=datos["code"], defaults={k: v for k, v in datos.items() if k != "code"}
            )
            verbo = "creado" if creado else "actualizado"
            if hablar:
                self.stdout.write(f"{verbo}: {plan.code} · {plan.name}")
        if not hablar:
            return
        self.stdout.write(
            self.style.WARNING(
                "Los planes quedan SIN PRECIO. Cárgalos desde el panel de Super Admin "
                "(/api/admin/plans/<id>/prices/) en COP y en USD."
            )
        )
