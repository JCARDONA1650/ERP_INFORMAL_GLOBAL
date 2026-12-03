"""Traduce errores del dominio a respuestas claras de la API."""
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from billing.services import PlanLimitExceeded, RegimeNotAllowed


def api_exception_handler(exc, context):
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
