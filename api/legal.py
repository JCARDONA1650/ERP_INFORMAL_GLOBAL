"""Parámetros legales de la empresa: los edita su área de nómina.

La empresa hereda los valores oficiales del país y puede poner los suyos encima.
Lo que no toque sigue actualizándose solo cuando la plataforma publique los del
año nuevo; lo que toque, manda.

Se edita por **fecha de vigencia**, no «el valor actual»: cuando en enero cambia
el salario mínimo se crea el juego del año nuevo y el anterior se queda donde
estaba, para que recalcular una quincena vieja siga dando lo mismo.
"""
import datetime as dt
from copy import deepcopy

from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from legal import schema
from legal.models import LegalParameterSet
from legal.services import (
    company_set_for,
    merge_values,
    official_set_for,
    origin_of,
    parameters_for,
)
from django.utils import timezone

from .permissions import IsBackoffice


def _fecha(request):
    """Fecha sobre la que se consulta. Por defecto, hoy."""
    crudo = request.query_params.get("date")
    if not crudo:
        return timezone.localdate()
    try:
        return serializers.DateField().to_internal_value(crudo)
    except serializers.ValidationError:
        return timezone.localdate()


def _resumen(juego: LegalParameterSet | None) -> dict | None:
    if juego is None:
        return None
    return {
        "id": juego.pk,
        "name": juego.name,
        "effective_from": juego.effective_from,
        "notes": juego.notes,
    }


class LegalParametersSerializer(serializers.Serializer):
    """Lo que manda el formulario: desde cuándo rige y qué valores cambian."""

    effective_from = serializers.DateField()
    name = serializers.CharField(max_length=80, required=False, allow_blank=True)
    notes = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    values = serializers.DictField(required=False)


class CompanyLegalParametersView(APIView):
    """Los valores legales con los que liquida esta empresa."""

    permission_classes = [IsBackoffice]

    def get(self, request):
        company = request.company
        cuando = _fecha(request)
        valores = parameters_for(company.country, cuando, company)
        propio = company_set_for(company, cuando)

        return Response(
            {
                "country": company.country,
                "date": cuando,
                "groups": schema.groups_for(company.country),
                "schema": schema.schema_for(company.country),
                # Lo que de verdad usa la nómina: oficial con lo propio encima.
                "values": valores,
                # De dónde sale cada bloque, para que se vea qué se hereda.
                "origin": origin_of(company.country, cuando, company),
                "official_set": _resumen(official_set_for(company.country, cuando)),
                "company_set": _resumen(propio),
                "company_values": propio.values if propio else {},
                # Lo que falta para poder liquidar con todas las reglas del país.
                "missing": schema.missing_required(company.country, valores),
            }
        )

    def put(self, request):
        """Guarda los valores propios de la empresa para una fecha de vigencia."""
        company = request.company
        entrada = LegalParametersSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data

        revisados = schema.validate(company.country, datos.get("values", {}))
        if not revisados.ok:
            return Response(
                {"code": "invalid_values", "errors": revisados.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        desde = datos["effective_from"]
        juego, creado = LegalParameterSet.objects.get_or_create(
            company=company,
            country=company.country,
            effective_from=desde,
            defaults={"name": datos.get("name") or f"{company.name} {desde:%Y}"},
        )
        if creado:
            # Un juego nuevo continúa el anterior de la empresa. Solo rige el más
            # reciente, así que empezar en blanco haría que a mitad de año se
            # perdieran los ajustes de enero sin que nadie lo pidiera.
            anterior = company_set_for(company, desde - dt.timedelta(days=1))
            if anterior is not None:
                juego.values = deepcopy(anterior.values)
        # Se mezcla con lo que ya tenía: el formulario puede mandar solo lo que cambió.
        juego.values = merge_values(juego.values, revisados.values)
        if datos.get("name"):
            juego.name = datos["name"]
        if "notes" in datos:
            juego.notes = datos["notes"]
        juego.save()

        self._auditar(request, juego, creado, revisados.values)
        return Response(
            {"saved": sorted(revisados.values), "set": _resumen(juego)},
            status=status.HTTP_201_CREATED if creado else status.HTTP_200_OK,
        )

    def delete(self, request):
        """Devuelve un valor a lo que diga el país (se deja de sobrescribir)."""
        company = request.company
        cuando = _fecha(request)
        propio = company_set_for(company, cuando)
        ruta = request.query_params.get("path")
        if propio is None or not ruta:
            return Response(
                {"detail": "Indica el valor a devolver a lo oficial."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        schema.clear_path(propio.values, ruta)
        propio.save()
        self._auditar(request, propio, False, {}, borrado=ruta)
        return Response({"reverted": ruta})

    @staticmethod
    def _auditar(request, juego, creado, valores, borrado=None):
        from accounts.services import audit

        if borrado:
            detalle = f"devuelto a lo oficial: {borrado}"
        else:
            detalle = f"{'alta' if creado else 'cambio'} · {', '.join(sorted(valores)) or 'sin valores'}"
        audit(
            request.user, "parametros_legales", "LegalParameterSet", juego.pk,
            f"{juego.effective_from}: {detalle}",
        )
