"""Avisa de los planes que están por vencer o que ya vencieron.

Pensado para correr una vez al día. Es idempotente: correrlo dos veces el mismo
día no duplica avisos ni correos.

    python manage.py notify_expirations
    python manage.py notify_expirations --date 2026-12-28 --dry-run
"""
import datetime as dt

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from notifications.expirations import HITOS, pending_for, run
from billing.models import STATUS_CANCELLED, Subscription


class Command(BaseCommand):
    help = "Crea y envía los avisos de vencimiento de los planes."

    def add_arguments(self, parser):
        parser.add_argument("--date", help="Simula otro día (AAAA-MM-DD).")
        parser.add_argument(
            "--dry-run", action="store_true",
            help="Muestra qué se avisaría, sin crear nada ni mandar correos.",
        )
        parser.add_argument(
            "--no-email", action="store_true", help="Crea los avisos pero no manda correos."
        )

    def handle(self, *args, **options):
        if options.get("date"):
            try:
                hoy = dt.date.fromisoformat(options["date"])
            except ValueError as exc:
                raise CommandError("La fecha debe tener formato AAAA-MM-DD.") from exc
        else:
            hoy = timezone.localdate()

        if options["dry_run"]:
            self.stdout.write(f"Simulación para el {hoy} (hitos: {', '.join(map(str, HITOS))} días)")
            total = 0
            for s in Subscription.objects.exclude(status=STATUS_CANCELLED).select_related("company", "plan"):
                pendiente = pending_for(s, hoy)
                if pendiente:
                    hito, _kind, nivel, titulo, _cuerpo = pendiente
                    self.stdout.write(f"  [{nivel}] {s.company.slug}: {titulo} ({hito})")
                    total += 1
            self.stdout.write(self.style.SUCCESS(f"{total} suscripción(es) avisarían hoy."))
            return

        resultado = run(hoy, send_mails=not options["no_email"])
        self.stdout.write(
            self.style.SUCCESS(
                f"{resultado['created']} aviso(s) nuevo(s), "
                f"{resultado['emailed']} enviado(s) por correo."
            )
        )
