"""How one service proves to another who it is: a one-minute token signed with a shared secret.

Internal endpoints only accept these, and the gateway never routes to them.
"""

import time

import jwt
from django.conf import settings
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import authentication, exceptions, permissions

SCHEME = "Service"
LIFETIME_SECONDS = 60


class ServicePrincipal:
    is_authenticated = True

    def __init__(self, name):
        self.name = name


def service_headers(audience):
    now = int(time.time())
    claims = {
        "iss": settings.SERVICE_NAME,
        "aud": audience,
        "iat": now,
        "exp": now + LIFETIME_SECONDS,
    }
    token = jwt.encode(claims, settings.INTERNAL_SERVICE_SECRET, algorithm="HS256")
    return {"Authorization": f"{SCHEME} {token}"}


class ServiceAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme != SCHEME:
            return None
        try:
            claims = jwt.decode(
                token,
                settings.INTERNAL_SERVICE_SECRET,
                algorithms=["HS256"],
                audience=settings.SERVICE_NAME,
                options={"require": ["iss", "aud", "exp"]},
            )
        except jwt.InvalidTokenError:
            raise exceptions.AuthenticationFailed("The service token is not valid.") from None
        return ServicePrincipal(claims["iss"]), token

    def authenticate_header(self, request):
        return SCHEME


class IsService(permissions.BasePermission):
    def has_permission(self, request, view):
        return isinstance(request.user, ServicePrincipal)


class InternalAPI:
    """Mix in to a view that only other Ledgerly services may call."""

    authentication_classes = [ServiceAuthentication]
    permission_classes = [IsService]
    throttle_classes = []


class ServiceAuthScheme(OpenApiAuthenticationExtension):
    target_class = ServiceAuthentication
    name = "serviceToken"

    def get_security_definition(self, auto_schema):
        return {"type": "apiKey", "in": "header", "name": "Authorization"}
