"""Rutas del panel de Super Admin, fuera de cualquier empresa."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CompanyViewSet, OverviewView, PlanPriceViewSet, PlanViewSet

router = DefaultRouter()
router.include_root_view = False
router.register("plans", PlanViewSet, basename="admin-plan")
router.register("prices", PlanPriceViewSet, basename="admin-price")
router.register("companies", CompanyViewSet, basename="admin-company")

urlpatterns = [
    path("overview/", OverviewView.as_view(), name="admin-overview"),
    path("", include(router.urls)),
]
