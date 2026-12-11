"""Traduce errores del dominio a respuestas claras de la API."""
import math

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import Throttled
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from billing.services import PlanLimitExceeded, RegimeNotAllowed


def _espera(segundos: int) -> str:
    """«20 segundos», «un minuto», «3 minutos»: como lo diría una persona."""
    if segundos <= 90:
        return f"{segundos} segundos" if segundos > 1 else "un segundo"
    return f"{math.ceil(segundos / 60)} minutos"


def api_exception_handler(exc, context):
    if isinstance(exc, Throttled):
        # El texto de DRF («Solicitud fue regulada (throttled)…») no lo entiende
        # quien está intentando entrar, y además decía una espera distinta de la
        # que mostraba la pantalla. Ahora el servidor dicta el mensaje y el
        # frontend lo repite tal cual: los dos dicen lo mismo porque son el mismo.
        segundos = int(exc.wait or 0)
        exc.detail = (
            f"Demasiados intentos. Espera {_espera(segundos)} e inténtalo de nuevo."
            if segundos
            else "Demasiados intentos. Espera un momento e inténtalo de nuevo."
        )
        respuesta = exception_handler(exc, context)
        if respuesta is not None:
            respuesta.data["retry_after_seconds"] = segundos
        return respuesta

    if isinstance(exc, PlanLimitExceeded):
        # 409 y no 403: no es falta de permisos, es que el plan llegó a su tope.
        # El cuerpo trae el límite, lo permitido y lo usado para que la pantalla
        # pueda decir exactamente qué pasó y qué hacer.
        return Response(exc.as_payload(), status=status.HTTP_409_CONFLICT)

    if isinstance(exc, RegimeNotAllowed):
        return Response(
            {"code": "regime_not_allowed", "detail": str(exc), "regime": exc.regime},
            status=status.HTTP_409_CONFLICT,
        )

    if isinstance(exc, DjangoValidationError):
        detail = exc.message_dict if hasattr(exc, "error_dict") else exc.messages
        exc = DRFValidationError(detail)

    return exception_handler(exc, context)
