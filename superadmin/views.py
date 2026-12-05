"""Panel de Super Admin: empresas, planes y suscripciones.

Vive fuera de cualquier empresa (`/api/admin/…`, sin slug), así que aquí no hay
empresa activa y los managers de dominio devuelven todo. Es intencional: desde
aquí se ve la plataforma entera.
"""
import datetime as dt

from django.db.models import Prefetch
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from billing.models import STATUS_CANCELLED, Plan, PlanPrice, Subscription
from billing.services import activate, current_subscription, reactivate, renew, suspend
from tenants.models import Company

from .permissions import IsSuperAdmin
from .serializers import (
    ActivateSerializer,
    CompanySerializer,
    PlanPriceSerializer,
    PlanSerializer,
    RenewSerializer,
    SubscriptionEventSerializer,
    SubscriptionSerializer,
    SuspendSerializer,
)

# Umbral del aviso temprano en el resumen del panel.
SOON_DAYS = 30


class PlanViewSet(viewsets.ModelViewSet):
    """Catálogo de planes. No se borran: se desactivan, para no romper el
    historial de las empresas que los tuvieron."""

    serializer_class = PlanSerializer
    permission_classes = [IsSuperAdmin]
    queryset = Plan.objects.prefetch_related("prices", "subscriptions").all()
    http_method_names = ["get", "post", "patch", "head", "options"]

    @action(detail=True, methods=["get", "post"], url_path="prices")
    def prices(self, request, pk=None):
        """Precios del plan. Un mismo plan puede cotizarse en COP y en USD."""
        plan = self.get_object()
        if request.method == "GET":
            return Response(PlanPriceSerializer(plan.prices.all(), many=True).data)
        serializer = PlanPriceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        precio, _ = PlanPrice.objects.update_or_create(
            plan=plan,
            currency=serializer.validated_data["currency"],
            interval=serializer.validated_data["interval"],
            defaults={"amount": serializer.validated_data["amount"]},
        )
        return Response(PlanPriceSerializer(precio).data, status=status.HTTP_201_CREATED)


class PlanPriceViewSet(mixins.DestroyModelMixin, viewsets.GenericViewSet):
    serializer_class = PlanPriceSerializer
    permission_classes = [IsSuperAdmin]
    queryset = PlanPrice.objects.all()


class CompanyViewSet(viewsets.ModelViewSet):
    """Empresas cliente. Se desactivan, no se borran: sus datos siguen ahí."""

    serializer_class = CompanySerializer
    permission_classes = [IsSuperAdmin]
    http_method_names = ["get", "post", "patch", "head", "options"]
    lookup_field = "slug"

    def get_queryset(self):
        qs = Company.objects.prefetch_related(
            Prefetch(
                "subscriptions",
                queryset=Subscription.objects.select_related("plan").order_by("-start_date", "-id"),
            ),
            "memberships",
        )
        params = self.request.query_params
        if (activa := params.get("active")) in ("true", "false"):
            qs = qs.filter(active=(activa == "true"))
        if pais := params.get("country"):
            qs = qs.filter(country=pais.upper())
        if buscar := params.get("search", "").strip():
            qs = qs.filter(name__icontains=buscar)
        return qs.order_by("name")

    # ── suscripción de la empresa ──

    @action(detail=True, methods=["get"], url_path="subscriptions")
    def subscriptions(self, request, slug=None):
        """Historial de suscripciones, de la más reciente a la más antigua."""
        company = self.get_object()
        datos = SubscriptionSerializer(
            company.subscriptions.select_related("plan").order_by("-start_date", "-id"), many=True
        ).data
        return Response(datos)

    @action(detail=True, methods=["post"], url_path="activate")
    def activate_plan(self, request, slug=None):
        """Contrata un plan. Si ya tenía otro, queda cancelado y este lo sustituye."""
        company = self.get_object()
        serializer = ActivateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = serializer.validated_data
        suscripcion = activate(
            company,
            datos["plan"],
            start_date=datos.get("start_date"),
            end_date=datos.get("end_date"),
            interval=datos["interval"],
            grace_days=datos["grace_days"],
            notes=datos.get("notes", ""),
            user=request.user,
        )
        return Response(SubscriptionSerializer(suscripcion).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="renew")
    def renew_plan(self, request, slug=None):
        suscripcion = self._current_or_404(self.get_object())
        if suscripcion is None:
            return self._sin_plan()
        serializer = RenewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data["until"] < suscripcion.end_date:
            return Response(
                {"detail": "La nueva fecha no puede ser anterior al vencimiento actual."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        renew(suscripcion, serializer.validated_data["until"], request.user)
        return Response(SubscriptionSerializer(suscripcion).data)

    @action(detail=True, methods=["post"], url_path="suspend")
    def suspend_plan(self, request, slug=None):
        suscripcion = self._current_or_404(self.get_object())
        if suscripcion is None:
            return self._sin_plan()
        serializer = SuspendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        suspend(suscripcion, request.user, serializer.validated_data.get("reason", ""))
        return Response(SubscriptionSerializer(suscripcion).data)

    @action(detail=True, methods=["post"], url_path="reactivate")
    def reactivate_plan(self, request, slug=None):
        suscripcion = self._current_or_404(self.get_object())
        if suscripcion is None:
            return self._sin_plan()
        reactivate(suscripcion, request.user)
        return Response(SubscriptionSerializer(suscripcion).data)

    @action(detail=True, methods=["get"], url_path="events")
    def events(self, request, slug=None):
        suscripcion = self._current_or_404(self.get_object())
        if suscripcion is None:
            return self._sin_plan()
        return Response(SubscriptionEventSerializer(suscripcion.events.all(), many=True).data)

    @staticmethod
    def _current_or_404(company):
        return current_subscription(company)

    @staticmethod
    def _sin_plan():
        return Response(
            {"detail": "La empresa no tiene un plan contratado."},
            status=status.HTTP_404_NOT_FOUND,
        )


class OverviewView(APIView):
    """Resumen de la plataforma: lo que el Super Admin mira al entrar."""

    permission_classes = [IsSuperAdmin]

    def get(self, request):
        hoy = timezone.localdate()
        limite = hoy + dt.timedelta(days=SOON_DAYS)
        # Una empresa desactivada no vence ni se bloquea: ya no opera. Dejarla
        # en las listas llenaba el resumen de avisos que nadie va a atender.
        vigentes = (
            Subscription.objects.exclude(status=STATUS_CANCELLED)
            .filter(company__active=True)
            .select_related("company", "plan")
            .order_by("end_date")
        )
        por_vencer = [s for s in vigentes if hoy <= s.end_date <= limite]
        vencidas = [s for s in vigentes if not s.is_live(hoy)]
        return Response(
            {
                "companies": {
                    "total": Company.objects.count(),
                    "active": Company.objects.filter(active=True).count(),
                    "by_country": {
                        pais: Company.objects.filter(country=pais).count() for pais in ("CO", "US")
                    },
                },
                "plans": {
                    "total": Plan.objects.count(),
                    "active": Plan.objects.filter(active=True).count(),
                },
                "subscriptions": {
                    "live": sum(1 for s in vigentes if s.is_live(hoy)),
                    "expiring_soon": SubscriptionSerializer(por_vencer, many=True).data,
                    "expired": SubscriptionSerializer(vencidas, many=True).data,
                },
            }
        )
