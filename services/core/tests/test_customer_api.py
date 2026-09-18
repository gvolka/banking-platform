import uuid

import pytest
from ledger.services.accounts import open_account, system_account

from tests.helpers import move

pytestmark = pytest.mark.django_db
ALICE, BOB = uuid.uuid4(), uuid.uuid4()


def test_open_and_list_my_accounts(api_as):
    alice = api_as(ALICE)
    response = alice.post("/v1/accounts", {"currency": "EUR", "name": "Holiday"})
    assert response.status_code == 201
    assert response.json()["available_balance"] == 0
    assert [account["name"] for account in alice.get("/v1/accounts").json()] == ["Holiday"]
    assert api_as(BOB).get("/v1/accounts").json() == []


def test_the_customer_id_in_the_body_is_ignored(api_as):
    body = {"currency": "GBP", "name": "Main", "customer_id": str(BOB)}
    assert api_as(ALICE).post("/v1/accounts", body).json()["customer_id"] == str(ALICE)


@pytest.mark.parametrize("claims", [{"kyc": "in_review"}, {"role": "admin", "mfa": True}])
def test_only_verified_customers_can_open_accounts(api_as, claims):
    response = api_as(ALICE, **claims).post("/v1/accounts", {"currency": "GBP", "name": "Main"})
    assert response.status_code == 403


def test_nobody_can_open_accounts_forever(api_as):
    alice, body = api_as(ALICE), {"currency": "GBP", "name": "Main"}
    codes = [alice.post("/v1/accounts", body).status_code for _ in range(11)]
    assert codes == [201] * 10 + [409]


def test_someone_elses_account_does_not_exist(api_as):
    account = open_account(customer_id=ALICE, currency="GBP", name="Main")
    for path in (f"/v1/accounts/{account.id}", f"/v1/accounts/{account.id}/transactions"):
        assert api_as(ALICE).get(path).status_code == 200
        assert api_as(BOB).get(path).status_code == 404


def test_transactions_come_newest_first_in_pages(api_as):
    account = open_account(customer_id=ALICE, currency="GBP", name="Main")
    for amount in range(1, 6):
        move(system_account("suspense", "GBP"), account, amount)
    alice = api_as(ALICE)
    first = alice.get(f"/v1/accounts/{account.id}/transactions?page_size=3").json()
    second = alice.get(first["next"]).json()
    amounts = [row["amount_minor"] for row in first["results"] + second["results"]]
    assert amounts == [5, 4, 3, 2, 1]


def test_a_customer_token_does_not_open_the_internal_api(api_as):
    assert api_as(ALICE).post("/internal/journals", {}).status_code in (401, 403)


def test_export_has_my_transactions_and_nobody_elses(api_as):
    account = open_account(customer_id=ALICE, currency="GBP", name="Main")
    other = open_account(customer_id=BOB, currency="GBP", name="Main")
    move(system_account("suspense", "GBP"), account, 5)
    move(system_account("suspense", "GBP"), other, 7)
    accounts = api_as(ALICE).get("/v1/me/export").json()["accounts"]
    assert [row["amount_minor"] for row in accounts[0]["transactions"]] == [5]
    assert len(accounts) == 1
