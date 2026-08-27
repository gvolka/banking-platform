from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from ledgerly_common.outbox.events import emit

from users.errors import ResetLinkExpired
from users.models import User
from users.serializers import check_password_strength
from users.services import tokens


def send_reset_link(email):
    user = User.objects.filter(email=email.strip().lower(), is_active=True).first()
    if user is None:
        return
    query = urlencode({"uid": user.id, "token": default_token_generator.make_token(user)})
    send_mail(
        "Reset your Ledgerly password",
        "Someone asked to reset your password. If it was you, use this link within an hour:\n\n"
        f"{settings.WEB_URL}/reset-password?{query}\n\n"
        "If it wasn't you, you can ignore this email.",
        None,
        [user.email],
    )


def reset(uid, token, new_password):
    user = User.objects.filter(id=uid, is_active=True).first()
    # The token is made from the current password hash, so using it once also cancels it
    if user is None or not default_token_generator.check_token(user, token):
        raise ResetLinkExpired()
    change(user, new_password)


@transaction.atomic
def change(user, new_password):
    """Set a new password and log out everywhere, in case the old one was stolen."""
    check_password_strength(new_password, user, "new_password")
    user.set_password(new_password)
    user.save()
    tokens.end_all_sessions(user)
    emit("PasswordChanged", user.id)
