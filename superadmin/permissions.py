from rest_framework.permissions import BasePermission


class IsSuperAdmin(BasePermission):
    """Solo el equipo de la plataforma.

    El panel de Super Admin vive fuera de cualquier empresa: desde aquí se crean
    los planes y se activan las suscripciones de todos los clientes.
    """

    message = "Esta sección es solo para el administrador de la plataforma."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_superuser)
