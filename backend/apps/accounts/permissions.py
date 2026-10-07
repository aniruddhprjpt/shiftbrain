from rest_framework.permissions import SAFE_METHODS, BasePermission


class HasBusiness(BasePermission):
    """Authenticated owner/manager attached to a business (superusers without one are refused)."""

    message = "Your account isn't linked to a business."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.business_id)


class IsOwnerOrReadOnly(BasePermission):
    message = "Only the business owner can change this."

    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or request.user.is_owner
