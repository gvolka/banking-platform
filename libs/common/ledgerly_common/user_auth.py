"""Checks customers' access tokens.

Identity signs them with a private key. Every service holds only the public key, so any of
them can check a token but none of them could make one.
"""

from rest_framework.permissions import BasePermission
from rest_framework_simplejwt.models import TokenUser


class Principal(TokenUser):
    """The caller, as described by their token. No database lookup needed."""

    @property
    def customer_id(self):
        return str(self.id)

    @property
    def role(self):
        return self.token.get("role", "")

    def __str__(self):
        return self.customer_id


class IsCustomer(BasePermission):
    def has_permission(self, request, view):
        return isinstance(request.user, Principal) and request.user.role == "customer"


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return isinstance(request.user, Principal) and request.user.role == "admin"
