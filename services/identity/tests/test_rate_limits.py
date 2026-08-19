import pytest

pytestmark = pytest.mark.django_db


def attempt(api, email, ip):
    body = {"email": email, "password": "guess"}
    return api.post("/v1/auth/login", body, HTTP_X_FORWARDED_FOR=ip).status_code


def test_one_account_is_protected_from_many_machines(api, alice):
    codes = [attempt(api, "Alice@example.com", f"10.0.0.{n}") for n in range(12)]
    assert codes == [401] * 10 + [429] * 2


def test_one_machine_can_not_try_many_accounts(api):
    codes = [attempt(api, f"user{n}@example.com", "10.0.0.1") for n in range(22)]
    assert codes == [401] * 20 + [429] * 2


def test_a_spoofed_address_does_not_help(api):
    codes = [attempt(api, f"user{n}@example.com", f"1.2.3.{n}, 10.0.0.1") for n in range(22)]
    assert codes[-1] == 429
