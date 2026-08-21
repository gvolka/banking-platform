"""Checks customers' access tokens.

Identity signs them with a private key. Every service holds only the public key, so any of
them can check a token but none of them could make one.
"""

import time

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

    @property
    def kyc_approved(self):
        return self.token.get("kyc") == "approved"

    @property
    def used_mfa(self):
        """Whether this session began with a one-time code as well as the password."""
        return bool(self.token.get("mfa"))

    def confirmed_mfa_within(self, seconds):
        """Whether they typed a one-time code very recently. For payments that need it."""
        return time.time() - self.token.get("mfa_at", 0) <= seconds

    def __str__(self):
        return self.customer_id


class IsCustomer(BasePermission):
    def has_permission(self, request, view):
        return isinstance(request.user, Principal) and request.user.role == "customer"


class IsVerifiedCustomer(IsCustomer):
    """A customer who has passed the identity check, which is needed to touch money."""

    message = "Finish the identity check first."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.kyc_approved


class IsAdmin(BasePermission):
    """Staff only, and only in a session that used MFA."""

    message = "This needs an admin who logged in with a one-time code."

    def has_permission(self, request, view):
        user = request.user
        return isinstance(user, Principal) and user.role == "admin" and user.used_mfa
