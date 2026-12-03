"""Campos de serializador que respetan la empresa de la petición."""
from rest_framework import serializers


class CompanyScopedPrimaryKeyRelatedField(serializers.PrimaryKeyRelatedField):
    """Relación limitada a los objetos de la empresa de la petición.

    `PrimaryKeyRelatedField(queryset=Modelo.objects.all())` evalúa el queryset al
    importar el módulo, cuando todavía no hay empresa activa: el filtro del manager
    no llega a aplicarse y quedaría abierto a objetos de otra empresa. Aquí se
    filtra en cada petición, que es cuando se sabe de qué empresa se trata.
    """

    def get_queryset(self):
        queryset = super().get_queryset()
        request = self.context.get("request")
        company = getattr(request, "company", None)
        if company is None:
            return queryset.none()
        return queryset.filter(company=company)
