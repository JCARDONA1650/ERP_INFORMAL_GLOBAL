"""Rutas que no pertenecen a ninguna empresa.

Van bajo `/api/` y no llevan slug: el estado del servicio y la autenticación, que
ocurre antes de saber a qué empresa entra la persona. Todo lo demás vive bajo
`/api/t/<empresa>/` (ver `api/urls.py`).
"""
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views
from .notifications import NotificationListView, NotificationReadView
from .plans import PublicPlanListView
from .users import ChangePasswordView

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="api-health"),
    # Sin sesión: es lo que mira quien todavía no es cliente.
    path("plans/", PublicPlanListView.as_view(), name="api-public-plans"),
    path("auth/login/", views.LoginView.as_view(), name="api-login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="api-refresh"),
    path("auth/me/", views.MeView.as_view(), name="api-me"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="api-change-password"),
    # Los avisos son de la persona, no de una empresa: puede tenerlos de varias.
    path("notifications/", NotificationListView.as_view(), name="api-notifications"),
    path("notifications/read/", NotificationReadView.as_view(), name="api-notifications-read"),
]
