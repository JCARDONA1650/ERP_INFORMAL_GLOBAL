"""Carga el catálogo inicial de planes, con su tarifa de lista.

Los límites son los acordados en el plan de trabajo. **Los precios son la
tarifa de lista**, la que se publica en /planes: la de un cliente concreto
puede ser otra, y esa se fija al contratar desde el panel de Super Admin, que
es quien manda sobre la suscripción. El comando es idempotente.

La tarifa anual es **diez veces la mensual**: se pagan diez meses y se usan
doce. Es la forma de decir «dos meses gratis» sin que haya que calcular nada.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from decimal import Decimal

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
    PlanPrice,
)

# Meses que se pagan en el plan anual: los otros dos van de regalo.
MESES_DEL_ANUAL = 10

# Quien liquida nómina legal colombiana también paga prima, cesantías y
# liquidaciones: no tendría sentido venderle lo uno sin lo otro.
PRESTACIONES_CO = [
    REGIME_CO_PRIMA,
    REGIME_CO_CESANTIAS,
    REGIME_CO_INTERESES,
    REGIME_CO_VACACIONES,
    REGIME_CO_LIQUIDACION,
]

# Todo se escribe en español, también lo de los planes de Estados Unidos: el
# idioma de origen de la aplicación es el español y el inglés sale del
# diccionario de traducción. Una descripción escrita directamente en inglés no
# tiene vuelta atrás, y se quedaba en inglés en la pantalla en español.
PLANES = [
    {
        "code": "co-basico", "price": ("COP", "139000"), "name": "Colombia Básico", "country": "CO", "sort_order": 10,
        "description": "Para una constructora pequeña que empieza.",
        "max_projects": 3, "max_supervisors": 3, "max_admins": 1, "max_hr_users": 1,
        "max_employees_total": 75, "max_employees_per_project": 25, "max_payrolls_per_month": 1,
        "allowed_regimes": [REGIME_INFORMAL],
        "features": {"finance": True, "reports_pdf": True},
    },
    {
        "code": "co-empresarial", "price": ("COP", "399000"), "name": "Colombia Empresarial", "country": "CO", "sort_order": 20,
        "description": "Varias obras a la vez y nómina legal colombiana.",
        "max_projects": 10, "max_supervisors": 8, "max_admins": 2, "max_hr_users": 2,
        "max_employees_total": 300, "max_employees_per_project": 60, "max_payrolls_per_month": 2,
        "allowed_regimes": [REGIME_INFORMAL, REGIME_CO_FORMAL, *PRESTACIONES_CO],
        "features": {"finance": True, "reports_pdf": True},
    },
    {
        "code": "co-corporativo", "price": ("COP", "840000"), "name": "Colombia Corporativo", "country": "CO", "sort_order": 30,
        "description": "Sin tope de obras ni de personal.",
        "max_projects": None, "max_supervisors": None, "max_admins": 5, "max_hr_users": 5,
        "max_employees_total": None, "max_employees_per_project": None, "max_payrolls_per_month": 4,
        "allowed_regimes": [REGIME_INFORMAL, REGIME_CO_FORMAL, *PRESTACIONES_CO],
        # Sin «api»: no existe. No hay claves de API, ni tokens de servicio, ni
        # nada que un cliente pueda llamar desde fuera; la API es la que usa la
        # propia aplicación, con la sesión de una persona. Estaba anunciado en
        # /planes, que es la página que alguien lee **antes** de escribirnos:
        # vender lo que no está hecho se paga en la primera reunión. Vuelve a
        # ponerse el día que exista, no antes.
        "features": {"finance": True, "reports_pdf": True},
    },
    {
        "code": "us-basic", "price": ("USD", "199"), "name": "United States Basic", "country": "US", "sort_order": 40,
        "description": "Una cuadrilla pequeña, una obra a la vez.",
        "max_projects": 3, "max_supervisors": 3, "max_admins": 1, "max_hr_users": 1,
        "max_employees_total": 75, "max_employees_per_project": 25, "max_payrolls_per_month": 1,
        "allowed_regimes": [REGIME_INFORMAL, REGIME_US_HOURLY],
        "features": {"finance": True, "reports_pdf": True},
    },
    {
        "code": "us-pro", "price": ("USD", "449"), "name": "United States Pro", "country": "US", "sort_order": 50,
        "description": "Varias obras y nómina dos veces al mes.",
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
            moneda, mensual = datos["price"]
            campos = {k: v for k, v in datos.items() if k not in ("code", "price")}
            plan, creado = Plan.objects.update_or_create(code=datos["code"], defaults=campos)
            self._cotizar(plan, moneda, Decimal(mensual))
            verbo = "creado" if creado else "actualizado"
            if hablar:
                self.stdout.write(f"{verbo}: {plan.code} · {plan.name} · {mensual} {moneda}/mes")
        if not hablar:
            return
        self.stdout.write(
            self.style.WARNING(
                "Esta es la tarifa de lista. El precio de un cliente concreto se fija "
                "al contratar, desde el panel de Super Admin."
            )
        )

    @staticmethod
    def _cotizar(plan, moneda: str, mensual: Decimal) -> None:
        for intervalo, importe in (
            ("monthly", mensual),
            ("yearly", mensual * MESES_DEL_ANUAL),
        ):
            PlanPrice.objects.update_or_create(
                plan=plan, currency=moneda, interval=intervalo, defaults={"amount": importe}
            )
