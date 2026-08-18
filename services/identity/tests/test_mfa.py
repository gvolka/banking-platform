import base64
import time

import pytest
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

pytestmark = pytest.mark.django_db


def code_for(secret, steps_ahead=0):
    totp = TOTP(base64.b32decode(secret))
    totp.time = time.time() + 30 * steps_ahead
    return f"{totp.token():06d}"


@pytest.fixture
def enrolled(api, login, alice):
    login(alice)
    secret = api.post("/v1/me/mfa/enrol").json()["secret"]
    body = api.post("/v1/me/mfa/confirm", {"code": code_for(secret)}).json()
    return secret, body["backup_codes"]


def finish(api, mfa_token, code):
    return api.post("/v1/auth/login/mfa", {"mfa_token": mfa_token, "code": code})


def test_enrolling_does_nothing_until_a_code_is_confirmed(api, login, alice):
    login(alice)
    api.post("/v1/me/mfa/enrol")
    assert api.post("/v1/me/mfa/confirm", {"code": "000000"}).status_code == 401
    assert login(alice)["mfa_required"] is False


def test_login_then_needs_a_code(api, login, alice, enrolled):
    secret, _ = enrolled
    body = login(alice)
    assert body["mfa_required"] is True
    assert "access" not in body

    code = code_for(secret, steps_ahead=1)
    assert finish(api, body["mfa_token"], code).status_code == 200
    # Someone who watched the customer type it can't use it again
    assert finish(api, body["mfa_token"], code).status_code == 401


def test_the_mfa_token_opens_nothing_else(api, login, alice, enrolled):
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {login(alice)['mfa_token']}")
    assert api.get("/v1/me").status_code == 401


def test_a_backup_code_works_once(api, login, alice, enrolled):
    _, backup_codes = enrolled
    mfa_token = login(alice)["mfa_token"]
    assert finish(api, mfa_token, backup_codes[0]).status_code == 200
    assert finish(api, mfa_token, backup_codes[0]).status_code == 401


def test_wrong_guesses_slow_down_the_next_one(api, login, alice, enrolled):
    secret, _ = enrolled
    mfa_token = login(alice)["mfa_token"]
    assert finish(api, mfa_token, "000000").status_code == 401
    # Even the right code has to wait now
    assert finish(api, mfa_token, code_for(secret, steps_ahead=1)).status_code == 401


def test_disabling_needs_the_password_and_a_code(api, alice, enrolled):
    secret, _ = enrolled
    code = code_for(secret, steps_ahead=1)
    wrong = api.post("/v1/me/mfa/disable", {"password": "nope", "code": code})
    assert wrong.status_code == 401
    right = api.post("/v1/me/mfa/disable", {"password": "correct-horse-battery", "code": code})
    assert right.status_code == 204
    assert not TOTPDevice.objects.exists()
