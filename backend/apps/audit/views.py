from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, serializers, viewsets

from apps.accounts.models import Role

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(source="actor.username", default=None, read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor",
            "actor_username",
            "action",
            "object_type",
            "object_id",
            "detail",
            "ip_address",
            "created_at",
        ]


@extend_schema(tags=["Audit"])
@extend_schema_view(
    list=extend_schema(summary="List audit entries", description="Administrators only."),
)
class AuditLogViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = AuditLog.objects.select_related("actor")
    serializer_class = AuditLogSerializer
    read_roles = {Role.ADMIN}
    filterset_fields = {
        "actor": ["exact"],
        "action": ["exact"],
        "object_type": ["exact"],
        "object_id": ["exact"],
        "created_at": ["gte", "lte"],
    }
    ordering_fields = ["created_at"]
