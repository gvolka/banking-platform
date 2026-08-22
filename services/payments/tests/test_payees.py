import uuid

import pytest

pytestmark = pytest.mark.django_db
ALICE = uuid.uuid4()


@pytest.fixture
def details(core):
    account = core.open()
    return {
        "name": "Bob Jones",
        "sort_code": account["sort_code"],
        "account_number": account["account_number"],
    }


def test_add_list_and_delete(api_as, details, identity):
    alice = api_as(ALICE)
    payee = alice.post("/v1/payees", details)
    assert payee.status_code == 201
    assert alice.post("/v1/payees", details).json()["error"]["code"] == "payee_exists"

    url = f"/v1/payees/{payee.json()['id']}"
    assert api_as(uuid.uuid4()).delete(url).status_code == 404
    assert alice.delete(url).status_code == 204
    assert alice.get("/v1/payees").json() == []


def test_a_wrong_name_needs_an_explicit_yes(api_as, details, identity):
    alice = api_as(ALICE)
    identity.answer = {"result": "close_match", "name": "Rob Jones"}
    checked = alice.post("/v1/payees/check", details).json()
    assert checked == {"name_check": "close_match", "suggested_name": "Rob Jones"}

    warned = alice.post("/v1/payees", details)
    assert warned.status_code == 409
    assert warned.json()["error"]["details"]["suggested_name"] == "Rob Jones"
    accepted = alice.post("/v1/payees", details | {"accept_mismatch": True})
    assert accepted.json()["name_check"] == "close_match"


def test_the_customer_decides_when_names_can_not_be_checked(api_as, details, identity):
    identity.answer = None
    response = api_as(ALICE).post("/v1/payees/check", details)
    assert response.json()["name_check"] == "unavailable"


def test_unknown_account(api_as, details, identity):
    response = api_as(ALICE).post("/v1/payees", details | {"account_number": "99999999"})
    assert response.status_code == 404


def test_only_verified_customers(api_as, details):
    assert api_as(ALICE, kyc="not_started").get("/v1/payees").status_code == 403
