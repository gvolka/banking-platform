import time
from contextlib import suppress
from datetime import timedelta

from django.db import transaction
from kyc.services.onboarding import status_of
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken, Token

from users.errors import SessionExpired
from users.models import User


class MfaToken(Token):
    """Proves the password was right, and is good for nothing but the MFA step."""

    token_type = "mfa"  # noqa: S105
    lifetime = timedelta(minutes=5)


def start_session(user, *, mfa=False):
    return _pair(user, mfa=mfa, mfa_at=int(time.time()) if mfa else None)


def confirm_mfa(user):
    """An access token that says a one-time code was typed just now."""
    return _pair(user, mfa=True, mfa_at=int(time.time()))["access"]


def user_from_mfa_token(raw):
    try:
        claims = MfaToken(raw).payload
    except TokenError:
        raise SessionExpired() from None
    user = User.objects.filter(id=claims["sub"], is_active=True).first()
    if user is None:
        raise SessionExpired()
    return user


def refresh_session(raw):
    """Swap a refresh token for a new pair. Each one works once.

    If a used token turns up again then someone has a copy of it. We can't tell the thief
    from the customer, so everybody holding a token for this user has to log in again.
    """
    with transaction.atomic():
        claims = _claims(raw)
        outstanding = OutstandingToken.objects.select_for_update().filter(jti=claims["jti"]).first()
        user = User.objects.filter(id=claims["sub"], is_active=True).first()
        if outstanding is None or user is None:
            raise SessionExpired()
        reused = BlacklistedToken.objects.filter(token=outstanding).exists()
        if reused:
            end_all_sessions(user)
        else:
            BlacklistedToken.objects.create(token=outstanding)
            pair = _pair(user, mfa=claims.get("mfa", False))
    # Raised outside the transaction, or it would undo the logouts
    if reused:
        raise SessionExpired()
    return pair


def end_session(raw):
    with suppress(TokenError):  # it may be over already
        RefreshToken(raw).blacklist()


def end_all_sessions(user):
    live = OutstandingToken.objects.filter(user=user, blacklistedtoken=None)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=token) for token in live], ignore_conflicts=True
    )


class _MaybeUsedToken(RefreshToken):
    """Checks the signature, expiry and type, but lets a used token through."""

    def check_blacklist(self):
        pass


def _claims(raw):
    try:
        return _MaybeUsedToken(raw).payload
    except TokenError:
        raise SessionExpired() from None


def _pair(user, *, mfa, mfa_at=None):
    refresh = RefreshToken.for_user(user)
    refresh["mfa"] = mfa
    access = refresh.access_token
    if mfa_at:
        access["mfa_at"] = mfa_at  # not kept on refresh, so it goes stale by itself
    # Read from the user every time, so a change takes effect at the next refresh
    access["role"] = user.role
    access["kyc"] = status_of(user)
    return {"access": str(access), "refresh": str(refresh)}
