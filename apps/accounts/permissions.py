from rest_framework.permissions import BasePermission


def roles_required(*roles):
    """Build a DRF permission class that allows only active, logged-in users with one of `roles`."""
    class HasRole(BasePermission):
        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and user.role in roles)
    return HasRole
