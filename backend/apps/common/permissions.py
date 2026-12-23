from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.models import Role

STAFF_ROLES = {Role.ADMIN, Role.HR, Role.VIEWER}


class RolePermission(BasePermission):
    """Views declare `read_roles` / `write_roles`; anything undeclared is admin-only to write."""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            allowed = getattr(view, "read_roles", STAFF_ROLES)
        else:
            allowed = getattr(view, "write_roles", {Role.ADMIN})
        return user.is_superuser or user.role in allowed
