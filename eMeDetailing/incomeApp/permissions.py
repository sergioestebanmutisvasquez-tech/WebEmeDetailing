from rest_framework.permissions import BasePermission


class EsDuenoOStaff(BasePermission):
    """Permite acceder o modificar una reserva solo a su dueño o a usuarios staff."""

    message = "No tienes permiso para acceder o modificar esta reserva."

    def has_object_permission(self, request, view, obj):
        if request.user and request.user.is_staff:
            return True
        return obj.cliente_id == request.user.id
