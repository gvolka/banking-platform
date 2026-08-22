from datetime import date

import jwt
import pytest
from cryptography.fernet import Fernet
from django.db import connection
from kyc.models import CustomerProfile, KycCheck

pytestmark = pytest.mark.django_db


def submit(api, name="Alice Smith", born="1990-05-17"):
    body = {"full_name": name, "date_of_birth": born, "address": "1 Test Street, London"}
    return api.post("/v1/me/kyc", body)


@pytest.mark.parametrize(
    ("name", "status"),
    [("Alice Smith", "approved"), ("Al Decline", "rejected"), ("Al Review", "in_review")],
)
def test_each_outcome_ends_up_in_the_next_token(api, login, alice, name, status):
    refresh = login(alice)["refresh"]
    assert submit(api, name).json()["kyc_status"] == status
    assert KycCheck.objects.get().outcome == status
    access = api.post("/v1/auth/refresh", {"refresh": refresh}).json()["access"]
    assert jwt.decode(access, options={"verify_signature": False})["kyc"] == status


def test_the_database_only_holds_ciphertext(api, login, alice):
    login(alice)
    submit(api)
    with connection.cursor() as cursor:
        cursor.execute("SELECT full_name, date_of_birth, address FROM kyc_customerprofile")
        row = " ".join(cursor.fetchone())
    assert not any(secret in row for secret in ("Alice", "1990", "Street"))
    assert CustomerProfile.objects.get().full_name == "Alice Smith"


def test_old_values_can_be_read_after_a_key_rotation(api, login, alice, settings):
    login(alice)
    submit(api)
    settings.FIELD_ENCRYPTION_KEYS = [
        Fernet.generate_key().decode(),
        *settings.FIELD_ENCRYPTION_KEYS,
    ]
    assert CustomerProfile.objects.get().full_name == "Alice Smith"


def test_details_can_only_be_sent_once(api, login, alice):
    login(alice)
    submit(api, "Al Decline")
    assert submit(api, "Alice Smith").status_code == 409


def test_bad_details_are_refused(api, login, alice):
    login(alice)
    child = date.today().replace(year=date.today().year - 17, day=1).isoformat()
    assert "date_of_birth" in submit(api, born=child).json()["error"]["details"]
    assert "full_name" in submit(api, name="Alice").json()["error"]["details"]


@pytest.mark.parametrize("name", ["Viktor Blackwood", "blackwood viktor", "Víktor Blackwod"])
def test_a_sanctions_match_always_goes_to_a_person(api, login, alice, name):
    login(alice)
    assert submit(api, name).json()["kyc_status"] == "in_review"
    assert CustomerProfile.objects.get().risk_rating == "high"
    assert "possible_sanctions_match" in KycCheck.objects.get().reasons


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("alice  SMITH", {"result": "match", "name": ""}),
        ("Alicia Smith", {"result": "close_match", "name": "Alice Smith"}),
        ("Bob Jones", {"result": "no_match", "name": ""}),
    ],
)
def test_name_match_gives_away_little(api, service_api, login, alice, typed, expected):
    login(alice)
    submit(api)
    url = f"/internal/customers/{alice.id}/name-match"
    assert service_api.post(url, {"name": typed}).json() == expected
    assert api.post(url, {"name": typed}).status_code == 401  # customers can not ask
