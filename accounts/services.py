from tenants.context import current_company

from .models import AuditLog


def audit(user, action: str, entity: str, entity_id="", detail: str = "") -> AuditLog:
    """Registra una acción sensible. `user` puede ser None (procesos del sistema).

    La empresa se toma de la petición en curso; queda nula en las acciones que no
    ocurren dentro de una empresa (Super Admin, comandos de consola).
    """
    if user is not None and not getattr(user, "is_authenticated", False):
        user = None
    return AuditLog.objects.create(
        company=current_company(),
        user=user,
        action=action,
        entity=entity,
        entity_id=str(entity_id),
        detail=detail,
    )
