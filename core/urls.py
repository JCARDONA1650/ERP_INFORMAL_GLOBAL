from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    # Sin empresa: estado del servicio y autenticación.
    path("api/", include("api.global_urls")),
    # Panel de la plataforma: empresas, planes y suscripciones.
    path("api/admin/", include("superadmin.urls")),
    # Con empresa: todo el negocio. El slug identifica al cliente.
    path("api/t/<slug:company>/", include("api.urls")),
    path("", include("accounts.urls")),
]
