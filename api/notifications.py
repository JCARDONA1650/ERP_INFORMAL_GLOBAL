"""Avisos de la persona que ha iniciado sesión.

Van fuera de `/api/t/<empresa>/` a propósito: una persona puede tener avisos de
varias empresas, y el Super Admin los tiene de todas. La campana de la aplicación
los pide una sola vez, no una por empresa.
"""
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.models import Notification
from notifications.services import mark_read

MAX_LISTADO = 50


class NotificationSerializer(serializers.ModelSerializer):
    company = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    company_name = serializers.CharField(source="company.name", read_only=True, default=None)

    class Meta:
        model = Notification
        fields = [
            "id", "kind", "level", "title", "body",
            "company", "company_name", "read_at", "created_at",
        ]
        read_only_fields = fields


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """Los avisos de la persona, los más recientes primero."""
        solo_sin_leer = request.query_params.get("unread") == "true"
        qs = Notification.objects.filter(user=request.user).select_related("company")
        if solo_sin_leer:
            qs = qs.filter(read_at__isnull=True)
        avisos = list(qs[:MAX_LISTADO])
        return Response(
            {
                "unread": Notification.objects.filter(user=request.user, read_at__isnull=True).count(),
                "results": NotificationSerializer(avisos, many=True).data,
            }
        )


class NotificationReadView(APIView):
    """Marca avisos como leídos. Sin cuerpo, los marca todos."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        ids = request.data.get("ids") or None
        if ids is not None and not isinstance(ids, list):
            return Response({"detail": "ids debe ser una lista."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"marked": mark_read(request.user, ids)})
