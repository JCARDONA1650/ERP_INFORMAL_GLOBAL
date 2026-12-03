"""Corta el acceso de una empresa cuyo plan venció."""
import re

from django.http import JsonResponse

from .services import current_subscription

# Dentro de /api/t/<empresa>/, lo único que sigue respondiendo con el plan vencido.
# Sin esto, la pantalla de «plan vencido» no podría contar ni cuándo venció.
EXENTAS = ("billing/status/",)

TENANT_PATH = re.compile(r"^/api/t/[-\w]+/(?P<rest>.*)$")


class SubscriptionGuardMiddleware:
    """Responde 402 a toda la empresa mientras el plan no esté vigente.

    402 y no 403: no es un problema de permisos de la persona —puede ser el mismo
    Administrador de siempre—, es que la empresa no tiene plan vigente. El frontend
    lo distingue y muestra la pantalla de plan vencido en lugar de «sin permisos».

    Se bloquea **todo**, incluida la marcación pública por QR: una empresa vencida
    no debe seguir registrando asistencia que luego habría que liquidar. Los datos
    no se tocan: al renovar, todo vuelve tal como estaba.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        company = getattr(request, "company", None)
        if company is None:
            return self.get_response(request)

        match = TENANT_PATH.match(request.path)
        if match and match["rest"].startswith(EXENTAS):
            return self.get_response(request)

        subscription = current_subscription(company)
        # Sin suscripción no se bloquea: una empresa recién creada, antes de que le
        # asignen plan, tiene que poder trabajar.
        if subscription is None or subscription.is_live():
            return self.get_response(request)

        return JsonResponse(
            {
                "code": "subscription_expired",
                "detail": (
                    f"El plan de {company.name} no está vigente. "
                    "Contacta al administrador de la plataforma para reactivarlo."
                ),
                "company": company.slug,
                "status": subscription.status,
                "end_date": subscription.end_date.isoformat(),
                "plan": subscription.plan.name,
            },
            status=402,
        )
