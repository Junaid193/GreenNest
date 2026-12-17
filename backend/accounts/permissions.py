from rest_framework.permissions import BasePermission

from .models import User


class IsAdminRole(BasePermission):
    message = 'Administrator access is required.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and (request.user.role == User.Role.ADMIN or request.user.is_superuser)
        )


class IsSellerRole(BasePermission):
    message = 'Seller account access is required.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.role == User.Role.SELLER
            and hasattr(request.user, 'seller_profile')
        )


class IsApprovedSeller(BasePermission):
    message = 'Your seller account must be approved by an administrator before performing this action.'

    def has_permission(self, request, view):
        if not (
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.role == User.Role.SELLER
            and hasattr(request.user, 'seller_profile')
        ):
            return False
        return request.user.seller_profile.approval_status == 'APPROVED'


class IsProductOwner(BasePermission):
    message = 'You do not have permission to access or modify another seller’s product.'

    def has_object_permission(self, request, view, obj):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and obj.seller_id == request.user.id
        )
