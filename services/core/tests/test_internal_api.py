import time
import uuid

import jwt
import pytest
from ledger.services.accounts import system_account

pytestmark = pytest.mark.django_db


def open_one(service_api, currency="GBP"):
    body = {"customer_id": str(uuid.uuid4()), "currency": currency, "name": "Main"}
    response = service_api.post("/internal/accounts", body)
    assert response.status_code == 201
    return response.json()


def journal(source, destination, amount, key="k"):
    return {
        "idem_key": key,
        "type": "transfer",
        "lines": [
            {"account_id": str(source), "amount_minor": -amount},
            {"account_id": str(destination), "amount_minor": amount},
        ],
    }


def test_post_a_journal_and_read_the_balance(service_api):
    account = open_one(service_api)
    bank = system_account("suspense", "GBP")
    body = journal(bank.id, account["id"], 2_500)
    assert service_api.post("/internal/journals", body).status_code == 201
    assert service_api.post("/internal/journals", body).status_code == 200  # replayed

    after = service_api.get(f"/internal/accounts/{account['id']}").json()
    assert after["ledger_balance"] == after["available_balance"] == 2_500


def test_reverse_a_journal(service_api):
    account, bank = open_one(service_api), system_account("suspense", "GBP")
    body = journal(bank.id, account["id"], 100)
    entry = service_api.post("/internal/journals", body).json()
    response = service_api.post(f"/internal/journals/{entry['id']}/reverse", {"idem_key": "r"})
    assert response.json()["reverses_id"] == entry["id"]
    assert service_api.get(f"/internal/accounts/{account['id']}").json()["ledger_balance"] == 0


def test_errors_have_one_shape(service_api):
    one, two = open_one(service_api), open_one(service_api)
    response = service_api.post("/internal/journals", journal(one["id"], two["id"], 1))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "insufficient_funds"

    response = service_api.post("/internal/accounts", {"currency": "XXX"})
    assert response.status_code == 400
    assert set(response.json()["error"]["details"]) == {"customer_id", "currency", "name"}


def token(settings, **claims):
    now = int(time.time())
    claims = {"iss": "payments", "aud": "core", "exp": now + 60} | claims
    return jwt.encode(claims, settings.INTERNAL_SERVICE_SECRET, algorithm="HS256")


@pytest.mark.parametrize("claims", [{"aud": "identity"}, {"exp": 1}])
def test_a_service_token_must_be_fresh_and_meant_for_us(api, settings, claims):
    header = f"Service {token(settings, **claims)}"
    response = api.post("/internal/accounts", {}, HTTP_AUTHORIZATION=header)
    assert response.status_code == 401


def test_internal_endpoints_are_closed_to_everyone_else(api):
    assert api.post("/internal/accounts", {}).status_code == 401


def test_find_an_account_by_its_numbers(service_api):
    account = open_one(service_api)
    bank = system_account("suspense", "GBP")
    find = "/internal/accounts/by-number/{}/{}"
    found = service_api.get(find.format("000000", account["account_number"]))
    assert found.json()["id"] == account["id"]
    assert service_api.get(find.format("123456", account["account_number"])).status_code == 404
    assert service_api.get(find.format("000000", bank.account_number)).status_code == 404


def test_system_accounts_can_be_looked_up_by_purpose(service_api):
    body = {"code": "card_clearing", "currency": "EUR"}
    first, again = (service_api.post("/internal/accounts/system", body).json() for _ in range(2))
    assert first["id"] == again["id"]
    assert first["customer_id"] is None
