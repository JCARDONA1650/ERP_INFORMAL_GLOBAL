"""Resolución de la empresa a partir del slug de la URL."""
import re

from django.http import JsonResponse
from django.utils import timezone

from .context import reset_current_company, set_current_company
from .models import Company

# /api/t/<empresa>/…  El slug se lee de la ruta y no del cuerpo ni de una cabecera:
# así no se puede cambiar de empresa a mitad de una petición.
TENANT_PATH = re.compile(r"^/api/t/(?P<slug>[-\w]+)(?:/|$)")


class TenantMiddleware:
    """Fija la empresa activa en las rutas con slug y la limpia siempre al terminar.

    Con la empresa activa también se activa **su zona horaria**. De ahí cuelga más
    de lo que parece: `timezone.localdate()` decide a qué día pertenece una
    marcación, y sin esto una entrada a las 11 de la noche en Bogotá se guardaría
    con la fecha del día siguiente, moviéndola de quincena.

    Solo resuelve la empresa; **no** decide si el usuario pertenece a ella. Eso lo
    hace el permiso `IsCompanyMember`, porque la autenticación JWT ocurre dentro de
    la vista, después del middleware.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.company = None
        match = TENANT_PATH.match(request.path)
        if not match:
            return self.get_response(request)

        company = Company.objects.filter(slug=match["slug"], active=True).first()
        if company is None:
            # 404 y no 403: no se revela si el slug existe pero está inactivo.
            return JsonResponse({"detail": "Empresa no encontrada."}, status=404)

        request.company = company
        token = set_current_company(company)
        try:
            # `override` devuelve la zona que hubiera antes en vez de desactivarla
            # sin más: desactivar a ciegas pisa la que tuviera quien llamó, y en
            # las pruebas y los comandos eso cambia de día las fechas.
            with timezone.override(company.timezone):
                return self.get_response(request)
        finally:
            reset_current_company(token)

    def process_view(self, request, view_func, view_args, view_kwargs):
        """Quita `company` de los argumentos de la vista.

        El slug sirve para enrutar y ya hizo su trabajo: la empresa está en
        `request.company`. Si se dejara, toda vista y toda acción de un ViewSet
        tendría que aceptar un argumento que no usa.
        """
        view_kwargs.pop("company", None)
        return None
