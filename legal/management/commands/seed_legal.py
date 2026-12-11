"""Carga los parámetros legales de arranque.

Lo que se carga aquí es lo **estructural**: los porcentajes y los topes que fija
la ley y que no cambian cada enero. Lo que sí cambia cada año —el salario
mínimo, el auxilio de transporte y la jornada semanal, que baja por etapas— se
deja **sin cargar a propósito**: un número plausible pero viejo no se nota hasta
que alguien cobra de menos. Esos tres los carga el área de nómina en
«Parámetros legales», y la liquidación avisa mientras falten.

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

# Colombia: Código Sustantivo del Trabajo, Ley 2466 de 2025 (recargos y hora
# nocturna), Ley 52 de 1975 (intereses) y artículo 114-1 del Estatuto
# Tributario. Sin salario mínimo, auxilio ni jornada: ver la nota de arriba.
COLOMBIA_ESTRUCTURAL = {
    "hora_nocturna_desde": "19:00",
    "hora_nocturna_hasta": "06:00",
    "recargos": {
        "nocturno": "35",
        "extra_diurna": "25",
        "extra_nocturna": "75",
        "dominical_festivo": "75",
    },
    "seguridad_social": {
        "salud": {"empleado": "4", "empleador": "8.5"},
        "pension": {"empleado": "4", "empleador": "12"},
        "fsp": {"desde_smmlv": "4", "tasa": "1"},
    },
    # Decreto 1607 de 2002: la construcción va en clase V.
    "arl": {
        "clase_i": "0.522", "clase_ii": "1.044", "clase_iii": "2.436",
        "clase_iv": "4.350", "clase_v": "6.960",
    },
    "parafiscales": {"sena": "2", "icbf": "3", "caja_compensacion": "4"},
    "exoneracion_114_1": {"aplica": True, "tope_smmlv": "10"},
    "prestaciones": {
        "prima": "8.3333",
        "cesantias": "8.3333",
        "intereses_cesantias": "12",
        "vacaciones": "4.17",
    },
    # El integral mínimo es estructural, no de cada año: son 10 SMMLV más el
    # 30 % de factor prestacional (CST art. 132). El valor en pesos sale solo,
    # multiplicando por el salario mínimo que cargue el área de nómina.
    "topes": {"ibc_minimo_smmlv": "1", "ibc_maximo_smmlv": "25", "salario_integral_smmlv": "13"},
}

JUEGOS = [
    {
        "country": "CO",
        "name": "Colombia 2026 · valores estructurales",
        "effective_from": dt.date(2026, 1, 1),
        "values": COLOMBIA_ESTRUCTURAL,
        "notes": (
            "Porcentajes y topes de la ley. FALTAN el salario mínimo, el auxilio de "
            "transporte y la jornada semanal: los fija el decreto de cada año y los "
            "carga el área de nómina."
        ),
    },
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
    help = "Carga los parámetros legales de arranque (Colombia y Estados Unidos)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force", action="store_true",
            help="Sobrescribe los valores de un juego que ya existe.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        # Se llama desde `seed_demo` y desde las pruebas: con --verbosity 0 calla.
        hablar = options.get("verbosity", 1) >= 1

        def decir(texto):
            if hablar:
                self.stdout.write(texto)

        for datos in JUEGOS:
            # `company=None` es lo que distingue el juego oficial del país de un
            # ajuste propio de una empresa, que puede tener la misma fecha.
            juego, creado = LegalParameterSet.objects.get_or_create(
                country=datos["country"],
                effective_from=datos["effective_from"],
                company=None,
                defaults={k: v for k, v in datos.items() if k not in ("country", "effective_from")},
            )
            if creado:
                decir(self.style.SUCCESS(f"creado: {juego}"))
            elif options["force"]:
                juego.name = datos["name"]
                juego.values = datos["values"]
                juego.notes = datos["notes"]
                juego.save()
                decir(self.style.WARNING(f"sobrescrito: {juego}"))
            else:
                decir(f"ya existía (usa --force para sobrescribir): {juego}")

        decir(
            self.style.WARNING(
                "Revisa las cifras contra la norma vigente del año antes de liquidar. "
                "Colombia queda sin salario mínimo, sin auxilio de transporte y sin "
                "jornada semanal: cárgalos en «Parámetros legales» con el decreto del año."
            )
        )
