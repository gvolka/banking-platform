"""One-time codes from an authenticator app, plus backup codes for a lost phone.

django-otp does the hard parts: it won't accept a code twice, and it makes the caller wait
longer after each wrong guess.
"""

import secrets
from base64 import b32encode

from django.db import transaction
from django_otp import user_has_device, verify_token
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice

from users.errors import MfaAlreadyOn, WrongCode

BACKUP_CODES = 8


def is_enabled(user):
    return user_has_device(user)


def check(user, code):
    kind = TOTPDevice if len(code) == 6 else StaticDevice
    device = kind.objects.filter(user=user, confirmed=True).first()
    if device is None or verify_token(user, device.persistent_id, code) is None:
        raise WrongCode()


def enrol(user):
    """Make a secret for the app. It does nothing until a code from it is confirmed."""
    if is_enabled(user):
        raise MfaAlreadyOn()
    TOTPDevice.objects.filter(user=user, confirmed=False).delete()
    device = TOTPDevice.objects.create(user=user, name="authenticator", confirmed=False)
    return {"secret": b32encode(device.bin_key).decode(), "otpauth_url": device.config_url}


@transaction.atomic
def confirm(user, code):
    device = TOTPDevice.objects.select_for_update().filter(user=user, confirmed=False).first()
    if device is None or not device.verify_token(code):
        raise WrongCode()
    device.confirmed = True
    device.save()

    codes = [secrets.token_hex(5) for _ in range(BACKUP_CODES)]
    backup = StaticDevice.objects.create(user=user, name="backup")
    backup.token_set.bulk_create([backup.token_set.model(device=backup, token=c) for c in codes])
    return codes


def disable(user):
    TOTPDevice.objects.filter(user=user).delete()
    StaticDevice.objects.filter(user=user).delete()
