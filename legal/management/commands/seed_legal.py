"""Carga los parámetros legales de arranque.

Hoy solo los de Estados Unidos, que es lo que usa la fase 5. Los de Colombia
llegan con la nómina legal colombiana (fase 6), que es cuando hacen falta.

**Las cifras hay que confirmarlas contra la norma vigente del año antes de
liquidar en producción.** Por eso son datos editables y no constantes del código.

    python manage.py seed_legal
    python manage.py seed_legal --force   # sobrescribe un juego ya cargado
"""
import datetime as dt

from django.core.management.base import BaseCommand
from django.db import transaction

from legal.models import LegalParameterSet

ESTADOS_UNIDOS_2026 = {
    # Fair Labor Standards Act, 29 U.S.C. §207: más de 40 horas en la semana
    # laboral se pagan a 1.5 veces la tarifa ordinaria.
    "overtime": {
        "weekly_threshold_hours": "40",
        "multiplier": "1.5",
        # Día en que empieza la semana laboral (0 = lunes). La FLSA deja elegirlo
        # al empleador, siempre que sea fijo.
        "workweek_starts_on": 0,
    },
    "minimum_wage": {
        # Salario mínimo federal.
        "federal": "7.25",
        # Por estado. Florida: Enmienda 2 de su Constitución.
        "by_state": {"FL": "15.00"},
        "default_state": "FL",
    },
    # 29 CFR Part 516: los registros de horas se conservan entre 2 y 3 años.
    "record_retention_years": 3,
}

JUEGOS = [
    {
        "country": "US",
        "name": "Estados Unidos 2026",
        "effective_from": dt.date(2026, 1, 1),
        "values": ESTADOS_UNIDOS_2026,
        "notes": (
            "Horas extra según la FLSA y salario mínimo de Florida. "
            "Confirmar las cifras contra la norma vigente antes de liquidar."
        ),
    },
]


class Command(BaseCommand):
    help = "Carga los parámetros legales de arranque (Estados Unidos)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force", action="store_true",
            help="Sobrescribe los valores de un juego que ya existe.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        for datos in JUEGOS:
            juego, creado = LegalParameterSet.objects.get_or_create(
                country=datos["country"],
                effective_from=datos["effective_from"],
                defaults={k: v for k, v in datos.items() if k not in ("country", "effective_from")},
            )
            if creado:
                self.stdout.write(self.style.SUCCESS(f"creado: {juego}"))
            elif options["force"]:
                juego.name = datos["name"]
                juego.values = datos["values"]
                juego.notes = datos["notes"]
                juego.save()
                self.stdout.write(self.style.WARNING(f"sobrescrito: {juego}"))
            else:
                self.stdout.write(f"ya existía (usa --force para sobrescribir): {juego}")

        self.stdout.write(
            self.style.WARNING(
                "Revisa las cifras contra la norma vigente del año antes de liquidar."
            )
        )
