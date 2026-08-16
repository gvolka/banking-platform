import pytest
from users.models import User

pytestmark = pytest.mark.django_db
PASSWORD = "correct-horse-battery"


def sign_up(api, email="alice@example.com", password=PASSWORD):
    return api.post("/v1/auth/signup", {"email": email, "password": password})


def test_sign_up_stores_an_argon2_hash(api):
    response = sign_up(api, "Alice@Example.com")
    assert response.status_code == 201
    assert "password" not in response.json()
    user = User.objects.get(email="alice@example.com")
    assert user.password.startswith("argon2$argon2id$")
    assert user.role == "customer"


def test_an_email_can_only_be_used_once(api):
    sign_up(api)
    response = sign_up(api, "ALICE@example.com")
    assert response.status_code == 400
    assert "email" in response.json()["error"]["details"]


@pytest.mark.parametrize("password", ["short", "password1234", "123456789012", "alice@example"])
def test_weak_passwords_are_refused(api, password):
    assert "password" in sign_up(api, password=password).json()["error"]["details"]


def test_nobody_can_sign_up_as_an_admin(api):
    api.post("/v1/auth/signup", {"email": "a@b.com", "password": PASSWORD, "role": "admin"})
    assert User.objects.get().role == "customer"
