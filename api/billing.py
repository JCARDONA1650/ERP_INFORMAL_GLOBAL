"""Qué plan tiene la empresa y cuánto lleva usado.

Lo consulta el Administrador en «Mi plan» y la aplicación para avisar cuando el
vencimiento se acerca.
"""
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.roles import ADMINISTRADOR, user_has_role
from billing.services import status_for

from .permissions import IsCompanyMember


class BillingStatusView(APIView):
    """Plan, límites, uso y vigencia de la empresa.

    Lo ve cualquier miembro —el aviso de vencimiento le importa a todos—, pero el
    precio acordado solo lo ve el Administrador: es información del contrato, no
    de la operación diaria.
    """

    permission_classes = [IsCompanyMember]

    def get(self, request):
        data = status_for(request.company)
        if data.get("has_plan") and not user_has_role(
            request.user, ADMINISTRADOR, company=request.company
        ):
            suscripcion = data["subscription"]
            for campo in ("price_amount", "price_currency", "interval"):
                suscripcion.pop(campo, None)
        return Response(data)
