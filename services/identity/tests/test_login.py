import jwt
import pytest
from django.conf import settings
from users.models import User

pytestmark = pytest.mark.django_db


def test_login_gives_a_token_other_services_can_check_with_the_public_key(login, alice):
    claims = jwt.decode(
        login(alice)["access"],
        settings.SIMPLE_JWT["VERIFYING_KEY"],
        algorithms=["RS256"],
        audience="ledgerly",
        issuer="ledgerly-identity",
    )
    assert claims["sub"] == str(alice.id)
    assert claims["role"] == "customer"
    assert claims["exp"] - claims["iat"] == pytest.approx(15 * 60, abs=2)


def test_wrong_password_and_unknown_email_look_the_same(api, alice):
    wrong = api.post("/v1/auth/login", {"email": alice.email, "password": "nope"})
    unknown = api.post("/v1/auth/login", {"email": "who@example.com", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_me_needs_a_token(api, login, alice):
    assert api.get("/v1/me").status_code == 401
    login(alice)
    assert api.get("/v1/me").json()["email"] == alice.email


def test_a_refresh_token_is_not_an_access_token(api, login, alice):
    refresh = login(alice)["refresh"]
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh}")
    assert api.get("/v1/me").status_code == 401


def test_a_disabled_user_is_locked_out(api, login, alice):
    tokens = login(alice)
    User.objects.update(is_active=False)
    assert api.get("/v1/me").status_code == 401
    assert api.post("/v1/auth/refresh", {"refresh": tokens["refresh"]}).status_code == 401
    assert login(alice)["error"]["code"] == "login_failed"


def test_refresh_rotates_and_reuse_ends_every_session(api, login, alice):
    first = login(alice)["refresh"]
    other_device = login(alice)["refresh"]
    second = api.post("/v1/auth/refresh", {"refresh": first}).json()["refresh"]
    assert second != first

    # A stolen copy of the first token shows up
    assert api.post("/v1/auth/refresh", {"refresh": first}).status_code == 401
    assert api.post("/v1/auth/refresh", {"refresh": second}).status_code == 401
    assert api.post("/v1/auth/refresh", {"refresh": other_device}).status_code == 401


def test_logout_kills_the_refresh_token(api, login, alice):
    refresh = login(alice)["refresh"]
    assert api.post("/v1/auth/logout", {"refresh": refresh}).status_code == 204
    assert api.post("/v1/auth/refresh", {"refresh": refresh}).status_code == 401
