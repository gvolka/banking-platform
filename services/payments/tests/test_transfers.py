import uuid

import pytest
from payments.models import Payee, Payment

pytestmark = pytest.mark.django_db
ALICE = uuid.uuid4()


@pytest.fixture
def mine(core):
    return core.open(ALICE, balance=10_000)


@pytest.fixture
def bob(core):
    return core.open()


@pytest.fixture
def payee(bob):
    return Payee.objects.create(
        customer_id=ALICE,
        name="Bob Jones",
        sort_code=bob["sort_code"],
        account_number=bob["account_number"],
        account_id=bob["id"],
        currency=bob["currency"],
        name_check="match",
    )


@pytest.fixture
def send(api_as, mine, payee):
    def _send(amount=2_500, who=ALICE, **changes):
        body = {
            "source_account_id": mine["id"],
            "payee_id": str(payee.id),
            "amount_minor": amount,
            "reference": "Dinner",
        } | changes
        body = {key: value for key, value in body.items() if value is not None}
        return api_as(who).post("/v1/transfers", body)

    return _send


def test_a_transfer_moves_the_money(send, core, mine, bob):
    response = send()
    assert response.status_code == 201
    assert response.json()["status"] == "posted"
    assert (core.balances[mine["id"]], core.balances[bob["id"]]) == (7_500, 2_500)
    texts = [line["description"] for journal in core.journals.values() for line in journal["lines"]]
    assert texts == [
        f"To {bob['account_number']} · Dinner",
        f"From {mine['account_number']} · Dinner",
    ]


def test_not_enough_money(send, core, mine):
    response = send(amount=10_001)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "insufficient_funds"
    assert core.balances[mine["id"]] == 10_000
    assert Payment.objects.get().status == "failed"


def test_money_between_my_own_accounts(send, core, mine):
    savings = core.open(ALICE)
    assert send(payee_id=None, destination_account_id=savings["id"]).status_code == 201
    assert core.balances[savings["id"]] == 2_500


def test_someone_elses_account_can_not_be_the_source_or_an_unchecked_destination(send, bob):
    assert send(source_account_id=bob["id"]).status_code == 404
    assert send(payee_id=None, destination_account_id=bob["id"]).status_code == 404
    assert send(who=uuid.uuid4()).status_code == 404
    assert not Payment.objects.exists()


def test_bad_requests(send, core, mine):
    euros = core.open(ALICE, currency="EUR")
    assert send(payee_id=None, destination_account_id=euros["id"]).status_code == 422
    assert send(payee_id=None, destination_account_id=mine["id"]).status_code == 422
    assert send(amount=0).status_code == 400
    assert send(amount=1.5).status_code == 400
    assert send(payee_id=None).status_code == 400
    assert send(reference="<script>").status_code == 400


def test_a_frozen_destination_after_the_hold_gives_the_money_back(send, core, mine, bob):
    bob["status"] = "closed"
    assert send().json()["error"]["code"] == "account_not_active"
    assert core.held(mine["id"]) == 0


def test_when_core_is_down_the_payment_waits(send, core):
    core.breaks = ["hold:before"]
    response = send()
    assert response.status_code == 202
    assert response.json()["status"] == "risk_check"


def test_i_only_see_my_own_payments(send, api_as):
    payment_id = send().json()["id"]
    mine = api_as(ALICE).get(f"/v1/payments/{payment_id}").json()
    assert [event["to_status"] for event in mine["events"]][-1] == "posted"
    assert len(api_as(ALICE).get("/v1/payments").json()["results"]) == 1
    stranger = api_as(uuid.uuid4())
    assert stranger.get(f"/v1/payments/{payment_id}").status_code == 404
    assert stranger.get("/v1/payments").json()["results"] == []
