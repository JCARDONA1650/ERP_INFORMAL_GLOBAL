"""Avisos de vencimiento del plan.

Se avisa en hitos fijos antes de la fecha y una vez cuando el acceso ya quedó
bloqueado. A cada persona le llega **una sola vez por hito**: el comando se puede
correr a diario, y dos veces el mismo día no duplica nada.
"""
import datetime as dt
import logging

from django.contrib.auth import get_user_model
from django.utils import timezone

from billing.models import STATUS_CANCELLED, Subscription
from tenants.models import ROLE_ADMINISTRADOR, Membership

from .models import KIND_PLAN_EXPIRED, KIND_PLAN_EXPIRING, LEVEL_CRITICAL, LEVEL_INFO, LEVEL_WARNING
from .services import notify, send_email

logger = logging.getLogger("notifications")

# Días antes del vencimiento en los que se avisa. 0 = el mismo día.
HITOS = (30, 15, 7, 3, 1, 0)

# A una semana o menos el aviso deja de ser informativo: a partir de ahí ya hay
# que hacer algo para que no se corte el acceso.
URGENTE_DESDE = 7


def _nivel(dias: int) -> str:
    if dias <= 0:
        return LEVEL_CRITICAL
    return LEVEL_WARNING if dias <= URGENTE_DESDE else LEVEL_INFO


def _cuando(dias: int) -> str:
    if dias == 0:
        return "hoy"
    return f"en {dias} día" if dias == 1 else f"en {dias} días"


def destinatarios(company):
    """Quién debe enterarse: los Administradores de la empresa y el equipo de la plataforma."""
    User = get_user_model()
    administradores = User.objects.filter(
        is_active=True,
        memberships__company=company,
        memberships__role=ROLE_ADMINISTRADOR,
        memberships__active=True,
    ).distinct()
    plataforma = User.objects.filter(is_active=True, is_superuser=True)
    return list(administradores) + [u for u in plataforma if u not in administradores]


def _aviso_por_vencer(subscription: Subscription, dias: int) -> tuple[str, str, str, str]:
    empresa = subscription.company.name
    titulo = f"El plan de {empresa} vence {_cuando(dias)}"
    cuerpo = (
        f"El plan «{subscription.plan.name}» de {empresa} vence el "
        f"{subscription.end_date:%d/%m/%Y} ({_cuando(dias)}).\n\n"
    )
    if subscription.grace_days:
        cuerpo += (
            f"Después del vencimiento quedan {subscription.grace_days} día(s) de gracia; "
            "pasados esos días el acceso se bloquea hasta que se renueve.\n"
        )
    else:
        cuerpo += "Si no se renueva, el acceso se bloquea al día siguiente.\n"
    return KIND_PLAN_EXPIRING, _nivel(dias), titulo, cuerpo


def _aviso_vencido(subscription: Subscription) -> tuple[str, str, str, str]:
    empresa = subscription.company.name
    titulo = f"El acceso de {empresa} está bloqueado"
    cuerpo = (
        f"El plan «{subscription.plan.name}» de {empresa} venció el "
        f"{subscription.end_date:%d/%m/%Y} y el acceso quedó bloqueado.\n\n"
        "Los datos están intactos: en cuanto se renueve la suscripción, todo vuelve "
        "a funcionar tal como estaba.\n"
    )
    return KIND_PLAN_EXPIRED, LEVEL_CRITICAL, titulo, cuerpo


def pending_for(subscription: Subscription, today: dt.date):
    """Qué aviso toca hoy para esa suscripción, o None.

    Devuelve `(hito, kind, nivel, titulo, cuerpo)`. El hito forma parte de la clave
    que evita repetir el aviso.
    """
    if subscription.status == STATUS_CANCELLED:
        return None

    dias = subscription.days_left(today)
    if dias in HITOS:
        kind, nivel, titulo, cuerpo = _aviso_por_vencer(subscription, dias)
        return f"D-{dias}", kind, nivel, titulo, cuerpo

    # Un único aviso el día en que el acceso se cierra de verdad.
    if today == subscription.blocks_on:
        kind, nivel, titulo, cuerpo = _aviso_vencido(subscription)
        return "bloqueado", kind, nivel, titulo, cuerpo

    return None


def run(today=None, *, send_mails: bool = True) -> dict:
    """Recorre las suscripciones vivas y avisa lo que toque hoy."""
    today = today or timezone.localdate()
    creados = enviados = 0

    suscripciones = (
        Subscription.objects.exclude(status=STATUS_CANCELLED)
        .select_related("company", "plan")
        .order_by("end_date")
    )
    for subscription in suscripciones:
        pendiente = pending_for(subscription, today)
        if pendiente is None:
            continue
        hito, kind, nivel, titulo, cuerpo = pendiente
        clave = f"{kind}:{subscription.pk}:{hito}"

        for persona in destinatarios(subscription.company):
            aviso = notify(
                persona, kind=kind, level=nivel, title=titulo, body=cuerpo,
                dedupe_key=clave, company=subscription.company, subscription=subscription,
            )
            if aviso is None:
                continue
            creados += 1
            if send_mails and send_email(aviso):
                enviados += 1

    logger.info("Avisos de vencimiento: %s creados, %s por correo", creados, enviados)
    return {"created": creados, "emailed": enviados, "date": today}
