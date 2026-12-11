"""Equipos desde la API.

Aquí sí entra el Supervisor, y es la única pantalla de este módulo en la que
entra: necesita ver la máquina que tiene en su obra, apuntar el horómetro y
avisar de un mantenimiento. Lo que no ve es cuánto costó. La línea que el resto
de la aplicación sostiene —el Supervisor no ve dinero— se sostiene también
aquí: los importes se quitan de la respuesta, no se ocultan en la pantalla.
"""
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.roles import ADMINISTRADOR, SUPERVISOR, user_has_role
from projects.models import Project
from purchases import asset_schema
from purchases.assets import (
    ACQUISITION_CHOICES,
    AVISO_DIAS,
    event_choices_for,
    EVENT_HOURMETER,
    EVENT_INSTALMENT,
    EVENT_MAINTENANCE,
    STATUS_CHOICES,
    Asset,
    AssetEvent,
    proximos_vencimientos,
)
from purchases.models import Purchase, Supplier
from purchases.services import PurchaseError, delete_event as borrar_evento, register_event

from .fields import CompanyScopedPrimaryKeyRelatedField
from .permissions import HasAnyRole, IsAdministrador, company_of

# Lo que un Supervisor puede apuntar de la máquina que tiene en la obra: lo que
# vio. Ni cuotas, ni pólizas, ni bajas, porque eso es dinero o es decisión.
EVENTOS_DEL_SUPERVISOR = (EVENT_HOURMETER, EVENT_MAINTENANCE)

# Y lo que puede **leer** de su historia: lo que la máquina hace, no lo que
# cuesta. Una cuota del crédito sin importe sigue diciendo que hay un crédito y
# cada cuánto se paga, y eso tampoco es suyo.
EVENTOS_FINANCIEROS = (EVENT_INSTALMENT,)


def _es_admin(request) -> bool:
    return user_has_role(request.user, ADMINISTRADOR, company=company_of(request))


class SinCostoParaElSupervisor:
    """Quita los importes cuando quien pregunta no es el Administrador."""

    campos_de_dinero: tuple[str, ...] = ("cost",)

    def to_representation(self, instancia):
        datos = super().to_representation(instancia)
        request = self.context.get("request")
        if request is not None and not _es_admin(request):
            for campo in self.campos_de_dinero:
                datos.pop(campo, None)
        return datos


class AssetEventSerializer(SinCostoParaElSupervisor, serializers.ModelSerializer):
    # El identificador del gasto también es dinero: dice que lo hubo.
    campos_de_dinero = ("cost", "expense_id")

    type_display = serializers.CharField(source="get_type_display", read_only=True)
    days_left = serializers.IntegerField(read_only=True)
    expense_id = serializers.IntegerField(source="expense.pk", read_only=True, default=None)

    class Meta:
        model = AssetEvent
        fields = [
            "id", "type", "type_display", "date", "due_on", "cost", "hourmeter",
            "notes", "days_left", "expense_id", "created_at",
        ]
        read_only_fields = ["id", "type_display", "days_left", "expense_id", "created_at"]

    # Lo mínimo que hace que el evento signifique algo, según su tipo. El tipo
    # y la fecha solos dicen «pasó algo» y nada más: quedaba una línea
    # «10/12/2026 · Mantenimiento · — · — · — · —» en la historia de la
    # máquina, que es justo lo que después se mira para decidir si se repara o
    # se da de baja.
    def _del_pais(self, tipo) -> None:
        """Un trámite que en este país no existe tampoco entra por la API.

        La pantalla ya no lo ofrece, pero filtrar solo ahí es filtrar solo
        para quien usa la pantalla.
        """
        empresa = company_of(self.context.get("request"))
        if empresa is None or tipo is None:
            return
        permitidos = {valor for valor, _ in event_choices_for(empresa.country)}
        if tipo not in permitidos:
            raise serializers.ValidationError(
                {"type": "Ese trámite no existe en el país de esta empresa."}
            )

    IMPRESCINDIBLE = {
        "hourmeter": ("hourmeter", "Escribe la lectura del horómetro."),
        "instalment": ("cost", "Escribe cuánto fue la cuota."),
        "insurance": ("due_on", "Escribe hasta cuándo cubre la póliza."),
        "soat": ("due_on", "Escribe hasta cuándo cubre el SOAT."),
        "tax_filing": ("due_on", "Escribe hasta cuándo vale la declaración."),
    }

    def validate(self, attrs):
        tipo = attrs.get("type")
        self._del_pais(tipo)
        campo, mensaje = self.IMPRESCINDIBLE.get(tipo, (None, None))
        if campo and attrs.get(campo) in (None, ""):
            raise serializers.ValidationError({campo: mensaje})
        if campo is None and not any(
            attrs.get(c) not in (None, "") for c in ("cost", "hourmeter", "notes", "due_on")
        ):
            raise serializers.ValidationError(
                "Escribe al menos el detalle, el costo o la lectura: el tipo y la "
                "fecha solos no dicen qué pasó."
            )
        return attrs


class AssetSerializer(SinCostoParaElSupervisor, serializers.ModelSerializer):
    campos_de_dinero = ("cost", "purchase")

    supplier = CompanyScopedPrimaryKeyRelatedField(
        queryset=Supplier.objects.all(), required=False, allow_null=True
    )
    project = CompanyScopedPrimaryKeyRelatedField(
        queryset=Project.objects.all(), required=False, allow_null=True
    )
    purchase = CompanyScopedPrimaryKeyRelatedField(
        queryset=Purchase.objects.all(), required=False, allow_null=True
    )

    supplier_name = serializers.CharField(source="supplier.name", read_only=True, default="")
    project_name = serializers.CharField(source="project.name", read_only=True, default="")
    acquisition_display = serializers.CharField(source="get_acquisition_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    is_owned = serializers.BooleanField(read_only=True)
    currency = serializers.SerializerMethodField()
    # Lo que vence de esta máquina, para no pedir los eventos solo por eso.
    next_due = serializers.SerializerMethodField()

    class Meta:
        model = Asset
        fields = [
            "id", "name", "brand", "model", "year", "serial", "engine_serial",
            "acquisition", "acquisition_display", "purchase", "supplier",
            "supplier_name", "cost", "currency", "bought_on", "in_service_on",
            "useful_life_months", "project", "project_name", "hourmeter",
            "status", "status_display", "is_owned", "notes", "country_data",
            "next_due", "created_at",
        ]
        read_only_fields = [
            "id", "acquisition_display", "status_display", "is_owned", "currency",
            "supplier_name", "project_name", "next_due", "created_at",
        ]
        validators: list = []

    def get_currency(self, activo) -> str:
        return activo.company.currency if activo.company_id else ""

    def get_next_due(self, activo) -> dict | None:
        """El vencimiento más cercano, ya pasado o por llegar.

        Primero se queda con **el último de cada tipo** y después elige el más
        cercano, igual que el aviso. Tomando sin más el `due_on` menor, un SOAT
        ya renovado seguiría siendo el «próximo vencimiento» de la ficha
        mientras no pasara su fecha.
        """
        ultimos: dict[str, object] = {}
        for e in activo.events.all():
            if not e.due_on:
                continue
            anterior = ultimos.get(e.type)
            if anterior is None or e.due_on > anterior.due_on:
                ultimos[e.type] = e
        evento = min(ultimos.values(), key=lambda e: e.due_on, default=None)
        if evento is None:
            return None
        return {
            "type": evento.type,
            "type_display": evento.get_type_display(),
            "due_on": evento.due_on,
            "days_left": evento.days_left,
        }

    def validate_serial(self, value: str) -> str:
        limpio = (value or "").strip().upper()
        if not limpio:
            return limpio
        repetido = Asset.objects.filter(serial=limpio)
        if self.instance:
            repetido = repetido.exclude(pk=self.instance.pk)
        if repetido.exists():
            raise serializers.ValidationError("Ya hay un equipo con ese serial.")
        return limpio

    def validate_country_data(self, datos):
        """Solo las claves del país, y bien escritas.

        El esquema es el mismo patrón de los parámetros legales: si el dato no
        existe para este país o está mal tecleado, se dice cuál y por qué, en
        vez de guardarlo y descubrirlo cuando haga falta.
        """
        if not isinstance(datos, dict):
            raise serializers.ValidationError("Se esperaba un objeto.")
        empresa = company_of(self.context.get("request"))
        pais = empresa.country if empresa else ""
        valores, errores = asset_schema.clean_country_data(pais, datos)
        if errores:
            raise serializers.ValidationError(errores)
        return valores


class PuedeVerEquipos(HasAnyRole):
    """Administrador: todo. Supervisor: lo suyo, y solo mirar.

    RRHH no entra: las máquinas no son su trabajo y verlas no le aporta nada.
    """

    allowed_roles = (ADMINISTRADOR, SUPERVISOR)

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        # El Supervisor escribe en un solo sitio: los eventos de su máquina, y
        # allí se comprueba cuáles. Lo demás —crear, editar la ficha— es del
        # Administrador.
        if view.action == "events":
            return True
        return _es_admin(request)


class AssetViewSet(viewsets.ModelViewSet):
    """Equipos: la máquina como ficha, con sus eventos y sus vencimientos."""

    serializer_class = AssetSerializer
    permission_classes = [PuedeVerEquipos]
    # El `delete` es para los eventos, no para la máquina: ver `destroy`.
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def destroy(self, request, *args, **kwargs):
        """Una máquina no se borra: se da de baja, y su historia se queda.

        Lo que sí se borra es un evento mal apuntado, y eso tiene su propia
        ruta. Aquí se dice en vez de devolver un 405 pelado, que no explica
        qué hacer en su lugar.
        """
        return Response(
            {
                "detail": "Un equipo no se borra: se le registra una «Baja o venta» y "
                "su historia se conserva."
            },
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def get_queryset(self):
        qs = Asset.objects.select_related("supplier", "project").prefetch_related("events")
        if not _es_admin(self.request):
            # El Supervisor solo ve las máquinas de las obras que lleva.
            qs = qs.filter(project__supervisors=self.request.user)

        p = self.request.query_params
        if project := p.get("project"):
            qs = qs.filter(project_id=project) if project.isdigit() else qs.none()
        if estado := p.get("status"):
            qs = qs.filter(status=estado)
        if forma := p.get("acquisition"):
            qs = qs.filter(acquisition=forma)
        if buscar := p.get("search", "").strip():
            qs = qs.filter(name__icontains=buscar)
        return qs.distinct().order_by("name")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=False, methods=["get"], url_path="schema")
    def schema(self, request):
        """Qué pide este país en una ficha, y las listas que usa la pantalla."""
        empresa = company_of(request)
        pais = empresa.country if empresa else ""
        return Response(
            {
                "country": pais,
                "groups": asset_schema.groups_for(pais),
                "schema": asset_schema.schema_for(pais),
                "acquisitions": [{"value": v, "label": t} for v, t in ACQUISITION_CHOICES],
                "statuses": [{"value": v, "label": t} for v, t in STATUS_CHOICES],
                # Filtrados por país: el SOAT no existe en Estados Unidos.
                "event_types": [
                    {"value": v, "label": t} for v, t in event_choices_for(pais)
                ],
                "supervisor_event_types": list(EVENTOS_DEL_SUPERVISOR),
                "financial_event_types": list(EVENTOS_FINANCIEROS),
            }
        )

    @action(detail=False, methods=["get"], url_path="alerts")
    def alerts(self, request):
        """Lo que vence pronto o ya venció. Lo mismo que avisa el tablero."""
        dias = request.query_params.get("days", "")
        try:
            dias = int(dias) if dias else AVISO_DIAS
        except ValueError:
            raise serializers.ValidationError({"days": "Escribe un número de días."})

        visibles = set(self.get_queryset().values_list("id", flat=True))
        eventos = [e for e in proximos_vencimientos(dias) if e.asset_id in visibles]
        return Response(
            [
                {
                    "asset": e.asset_id,
                    "asset_name": str(e.asset),
                    "type": e.type,
                    "type_display": e.get_type_display(),
                    "due_on": e.due_on,
                    "days_left": e.days_left,
                }
                for e in eventos
            ]
        )

    @action(detail=True, methods=["get", "post"], url_path="events")
    def events(self, request, pk=None):
        """La historia de la máquina: talleres, pólizas, cuotas y lecturas."""
        activo = self.get_object()
        if request.method == "GET":
            eventos = activo.events.select_related("expense")
            if not _es_admin(request):
                eventos = eventos.exclude(type__in=EVENTOS_FINANCIEROS)
            if tipo := request.query_params.get("type"):
                eventos = eventos.filter(type=tipo)
            salida = AssetEventSerializer(
                eventos, many=True, context=self.get_serializer_context()
            )
            return Response(salida.data)

        serializer = AssetEventSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        datos = dict(serializer.validated_data)

        if not _es_admin(request):
            if datos["type"] not in EVENTOS_DEL_SUPERVISOR:
                raise serializers.ValidationError(
                    {"type": "Desde la obra solo se apunta el horómetro y el mantenimiento."}
                )
            # Un Supervisor no teclea importes en ninguna pantalla. Si llega uno
            # —por la API, no por la pantalla— se ignora, no se guarda a medias.
            datos.pop("cost", None)

        evento = AssetEvent(asset=activo, **datos)
        try:
            evento = register_event(evento, request.user)
        except PurchaseError as exc:
            raise serializers.ValidationError({"cost": str(exc)}) from exc

        salida = AssetEventSerializer(evento, context=self.get_serializer_context())
        return Response(salida.data, status=status.HTTP_201_CREATED)

    @action(
        detail=True, methods=["delete"], url_path=r"events/(?P<event_id>\d+)",
        permission_classes=[IsAdministrador],
    )
    def delete_event(self, request, pk=None, event_id=None):
        """Quita un evento mal apuntado, con su gasto si lo tenía.

        Solo el Administrador: se lleva por delante un gasto de Finanzas, igual
        que borrar una compra.
        """
        activo = self.get_object()
        evento = activo.events.filter(pk=event_id).first()
        if evento is None:
            return Response(
                {"detail": "Ese evento no es de este equipo."},
                status=status.HTTP_404_NOT_FOUND,
            )
        borrar_evento(evento, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
