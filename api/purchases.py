"""Compras y proveedores desde la API.

El Supervisor no entra: no ve dinero en ninguna pantalla y las compras son
dinero. Quien compra es el Administrador.
"""
from datetime import date

from django.http import FileResponse, Http404
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.services import audit
from projects.models import Project
from purchases.models import (
    Purchase,
    PurchaseCategory,
    PurchaseLine,
    Supplier,
    clave_fiscal,
)
from purchases.overview import overview
from purchases.services import delete_purchase, save_purchase

from .fields import CompanyScopedPrimaryKeyRelatedField
from .permissions import IsAdministrador, company_of


class SupplierSerializer(serializers.ModelSerializer):
    purchases = serializers.IntegerField(source="purchases.count", read_only=True)

    class Meta:
        model = Supplier
        fields = [
            "id", "tax_id", "name", "contact_name", "phone", "email", "city",
            "notes", "active", "purchases",
        ]
        read_only_fields = ["id", "purchases"]
        # La unicidad por empresa la valida el modelo; el validador automático
        # de DRF no sabe de empresas y pediría el campo `company`.
        validators: list = []

    def validate_tax_id(self, value: str) -> str:
        limpio = value.strip().upper().replace(".", "")
        if not limpio:
            raise serializers.ValidationError("El documento del proveedor es obligatorio.")

        # Se compara por la clave, no por el texto: con y sin dígito de
        # verificación es el mismo NIT, y tenerlo dos veces deja registrar la
        # misma factura dos veces.
        clave = clave_fiscal(limpio)
        otros = Supplier.objects.all()
        if self.instance:
            otros = otros.exclude(pk=self.instance.pk)
        for proveedor in otros.only("id", "tax_id", "name"):
            if clave_fiscal(proveedor.tax_id) == clave:
                raise serializers.ValidationError(
                    f"«{proveedor.name}» ya está registrado con ese documento "
                    f"({proveedor.tax_id})."
                )
        return limpio


class PurchaseCategorySerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = PurchaseCategory
        fields = ["id", "name", "kind", "kind_display", "active"]
        read_only_fields = ["id", "kind_display"]
        validators: list = []


class PurchaseLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseLine
        fields = ["id", "description", "quantity", "unit", "unit_price", "amount"]
        read_only_fields = ["id", "amount"]


class PurchaseSerializer(serializers.ModelSerializer):
    lines = PurchaseLineSerializer(many=True)
    supplier = CompanyScopedPrimaryKeyRelatedField(queryset=Supplier.objects.all())
    category = CompanyScopedPrimaryKeyRelatedField(queryset=PurchaseCategory.objects.all())
    project = CompanyScopedPrimaryKeyRelatedField(queryset=Project.objects.all())

    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_kind = serializers.CharField(source="category.kind", read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True)
    currency = serializers.CharField(read_only=True)
    expense_id = serializers.IntegerField(source="expense.pk", read_only=True, default=None)
    # El adjunto no viaja en el JSON: se sube aparte, como la foto de una
    # marcación. Aquí solo se dice si lo hay.
    has_attachment = serializers.SerializerMethodField()

    class Meta:
        model = Purchase
        fields = [
            "id", "date", "supplier", "supplier_name", "category", "category_name",
            "category_kind", "project", "project_name", "doc_type", "doc_number",
            "subtotal", "tax", "total", "currency", "original_currency",
            "original_amount", "fx_rate", "notes", "lines", "expense_id",
            "has_attachment", "created_at",
        ]
        read_only_fields = ["id", "total", "currency", "expense_id", "created_at"]
        validators: list = []

    def get_has_attachment(self, compra) -> bool:
        return bool(compra.attachment)

    def validate(self, attrs):
        lineas = attrs.get("lines")
        if lineas is not None and not lineas:
            raise serializers.ValidationError(
                {"lines": "Una compra necesita al menos una línea: qué se compró."}
            )
        numero = (attrs.get("doc_number") or "").strip().upper()
        proveedor = attrs.get("supplier") or getattr(self.instance, "supplier", None)
        if numero and proveedor:
            repetida = Purchase.objects.filter(supplier=proveedor, doc_number=numero)
            if self.instance:
                repetida = repetida.exclude(pk=self.instance.pk)
            if repetida.exists():
                raise serializers.ValidationError(
                    {"doc_number": "Ese documento ya está registrado para este proveedor."}
                )
        return attrs


class SupplierViewSet(viewsets.ModelViewSet):
    """Proveedores. No se borran: se desactivan, como las obras."""

    serializer_class = SupplierSerializer
    permission_classes = [IsAdministrador]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = Supplier.objects.all()
        p = self.request.query_params
        if (activo := p.get("active")) in ("true", "false"):
            qs = qs.filter(active=(activo == "true"))
        if buscar := p.get("search", "").strip():
            qs = qs.filter(name__icontains=buscar)
        return qs.order_by("name")


class PurchaseCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = PurchaseCategorySerializer
    permission_classes = [IsAdministrador]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = PurchaseCategory.objects.all()
        if (activa := self.request.query_params.get("active")) in ("true", "false"):
            qs = qs.filter(active=(activa == "true"))
        return qs.order_by("kind", "name")


class PurchaseViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.ListModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Compras. Cada una deja **un** gasto en Finanzas, enlazado."""

    serializer_class = PurchaseSerializer
    permission_classes = [IsAdministrador]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = Purchase.objects.select_related("supplier", "category", "project").prefetch_related(
            "lines"
        )
        p = self.request.query_params
        if project := p.get("project"):
            qs = qs.filter(project_id=project) if project.isdigit() else qs.none()
        if supplier := p.get("supplier"):
            qs = qs.filter(supplier_id=supplier) if supplier.isdigit() else qs.none()
        if kind := p.get("kind"):
            qs = qs.filter(category__kind=kind)
        if desde := p.get("from"):
            qs = qs.filter(date__gte=desde)
        if hasta := p.get("to"):
            qs = qs.filter(date__lte=hasta)
        return qs.order_by("-date", "-id")

    def _guardar(self, serializer, instancia=None) -> Purchase:
        datos = dict(serializer.validated_data)
        lineas = datos.pop("lines", [])
        compra = instancia or Purchase(created_by=self.request.user)
        for campo, valor in datos.items():
            setattr(compra, campo, valor)
        return save_purchase(compra, lineas, self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        compra = self._guardar(serializer)
        return Response(self.get_serializer(compra).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        compra = self.get_object()
        serializer = self.get_serializer(compra, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        compra = self._guardar(serializer, compra)
        return Response(self.get_serializer(compra).data)

    def destroy(self, request, *args, **kwargs):
        delete_purchase(self.get_object(), request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=True, methods=["get", "post"], url_path="attachment",
        parser_classes=[MultiPartParser, FormParser],
    )
    def attachment(self, request, pk=None):
        """El soporte: la foto del recibo o el PDF de la factura.

        Va aparte del JSON porque es un archivo, y porque así se registra la
        compra primero y se adjunta después, que es el orden en que ocurre:
        se teclea lo que se pagó y luego se busca el papel.
        """
        compra = self.get_object()
        if request.method == "GET":
            if not compra.attachment:
                raise Http404
            return FileResponse(compra.attachment.open("rb"))

        archivo = request.FILES.get("attachment")
        if archivo is None:
            return Response(
                {"attachment": "No llegó ningún archivo."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        compra.attachment = archivo
        compra.save(update_fields=["attachment"])
        audit(request.user, "adjuntar", "Purchase", compra.pk, archivo.name[:120])
        return Response(self.get_serializer(compra).data)


class PurchaseOverviewView(APIView):
    """El tablero de compras: las cinco preguntas, en una sola petición.

    Es del Administrador, como las compras: todo lo que hay aquí son importes.
    """

    permission_classes = [IsAdministrador]

    def get(self, request):
        desde = _fecha(request, "from")
        hasta = _fecha(request, "to")
        if desde and hasta and desde > hasta:
            raise serializers.ValidationError(
                {"detail": "La fecha inicial no puede ser mayor que la final."}
            )
        empresa = company_of(request)
        return Response(overview(desde, hasta, empresa.currency if empresa else ""))


def _fecha(request, nombre):
    crudo = request.query_params.get(nombre)
    if not crudo:
        return None
    try:
        return date.fromisoformat(crudo)
    except ValueError as exc:
        raise serializers.ValidationError(
            {nombre: "Usa el formato AAAA-MM-DD."}
        ) from exc
