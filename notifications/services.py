"""Creación y envío de avisos.

El correo se manda **después** de guardar el aviso: si el servidor de correo está
caído, la persona igual lo ve en la aplicación. Al revés —mandar primero y guardar
después— se perdería el aviso justo cuando más falta hace.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Notification

logger = logging.getLogger("notifications")


@transaction.atomic
def notify(user, *, kind: str, title: str, body: str, dedupe_key: str,
           level: str = "info", company=None, subscription=None) -> Notification | None:
    """Crea el aviso si esa persona no lo tenía ya.

    Devuelve None cuando ya existía: así el comando de avisos puede correr a
    diario (o dos veces el mismo día) sin repetir nada.
    """
    if user is None or not getattr(user, "is_active", False):
        return None
    try:
        with transaction.atomic():
            return Notification.objects.create(
                user=user, company=company, subscription=subscription,
                kind=kind, level=level, title=title, body=body, dedupe_key=dedupe_key,
            )
    except IntegrityError:
        return None  # ya avisado


def send_email(notification: Notification) -> bool:
    """Manda el aviso por correo. Un fallo no rompe nada: el aviso ya está guardado."""
    destino = (notification.user.email or "").strip()
    if not destino:
        return False
    try:
        send_mail(
            subject=notification.title,
            message=notification.body,
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
            recipient_list=[destino],
            fail_silently=False,
        )
    except Exception:  # noqa: BLE001 - el correo no debe tumbar el proceso de avisos
        logger.exception("No se pudo enviar el aviso %s a %s", notification.pk, destino)
        return False
    notification.sent_email_at = timezone.now()
    notification.save(update_fields=["sent_email_at"])
    return True


def unread_for(user):
    return Notification.objects.filter(user=user, read_at__isnull=True)


def mark_read(user, ids=None) -> int:
    """Marca como leídos los avisos indicados, o todos si no se indica ninguno."""
    qs = unread_for(user)
    if ids:
        qs = qs.filter(pk__in=ids)
    return qs.update(read_at=timezone.now())
