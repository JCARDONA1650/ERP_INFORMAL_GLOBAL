"""Compras y proveedores desde la API.

El Supervisor no entra: no ve dinero en ninguna pantalla y las compras son
dinero. Quien compra es el Administrador.
"""
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.response import Response

from projects.models import Project
from purchases.models import Purchase, PurchaseCategory, PurchaseLine, Supplier
from purchases.services import delete_purchase, save_purchase

from .fields import CompanyScopedPrimaryKeyRelatedField
from .permissions import IsAdministrador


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
        repetido = Supplier.objects.filter(tax_id=limpio)
        if self.instance:
            repetido = repetido.exclude(pk=self.instance.pk)
        if repetido.exists():
            raise serializers.ValidationError("Ya hay un proveedor con ese documento.")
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

    class Meta:
        model = Purchase
        fields = [
            "id", "date", "supplier", "supplier_name", "category", "category_name",
            "category_kind", "project", "project_name", "doc_type", "doc_number",
            "subtotal", "tax", "total", "currency", "original_currency",
            "original_amount", "fx_rate", "notes", "lines", "expense_id", "created_at",
        ]
        read_only_fields = ["id", "total", "currency", "expense_id", "created_at"]
        validators: list = []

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
