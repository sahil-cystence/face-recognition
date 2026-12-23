from rest_framework.throttling import BaseThrottle

from .models import AuditLog


def record(request, action, obj=None, *, actor=None, **detail):
    user = actor or getattr(request, "user", None)
    AuditLog.objects.create(
        actor=user if user is not None and user.is_authenticated else None,
        action=action,
        object_type=obj._meta.label if obj is not None else "",
        object_id=str(obj.pk) if obj is not None else "",
        detail=detail,
        ip_address=_client_ip(request),
    )


def _client_ip(request):
    # Same rule as the login throttle: X-Forwarded-For counts only behind NUM_PROXIES proxies.
    ident = BaseThrottle().get_ident(request)
    return ident or None


class AuditedMixin:
    """Record create and update calls of a ModelViewSet, naming fields but never values."""

    def perform_create(self, serializer):
        obj = serializer.save()
        record(self.request, f"{obj._meta.model_name}.create", obj)

    def perform_update(self, serializer):
        fields = sorted(serializer.validated_data)
        obj = serializer.save()
        record(self.request, f"{obj._meta.model_name}.update", obj, fields=fields)
