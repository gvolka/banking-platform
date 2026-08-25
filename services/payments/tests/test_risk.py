import pytest
from payments.errors import NotInReview
from payments.models import Payment
from payments.services import engine

pytestmark = pytest.mark.django_db


@pytest.fixture
def rich(core, mine):
    core.balances[mine["id"]] = 100_000_00
    return mine


def test_a_large_payment_waits_for_a_person(send, core, rich, bob):
    response = send(amount=5_000_00)
    assert (response.status_code, response.json()["status"]) == (202, "in_review")
    assert core.balances[bob["id"]] == 0

    payment = Payment.objects.get()
    assert payment.events.last().reason == "large_amount"
    engine.approve(payment, actor="admin-1", reason="Called the customer")
    assert payment.status == "posted"
    assert core.balances[bob["id"]] == 5_000_00
    assert payment.events.get(to_status="hold_placed").actor == "admin-1"
    with pytest.raises(NotInReview):
        engine.approve(payment, actor="admin-1", reason="again")


def test_a_rejected_payment_never_moves_money(send, core, rich):
    send(amount=5_000_00)
    payment = Payment.objects.get()
    engine.reject(payment, actor="admin-1", reason="Looks like a scam")
    assert payment.status == "rejected"
    assert core.balances[rich["id"]] == 100_000_00
    with pytest.raises(NotInReview):
        engine.approve(payment, actor="admin-1", reason="changed my mind")


def test_many_payments_in_a_row_get_looked_at(send):
    assert [send(amount=1).status_code for _ in range(6)] == [201] * 5 + [202]


def test_the_daily_limit_is_a_hard_stop(send, core, rich, settings):
    settings.REVIEW_AMOUNT_MINOR = 10**9
    assert send(amount=15_000_00).status_code == 201
    assert send(amount=5_000_01).json()["error"]["code"] == "daily_limit_reached"
    assert send(amount=5_000_00).status_code == 201


def test_moving_your_own_money_is_not_limited(send, core, rich):
    savings = core.open(rich["customer_id"])
    response = send(amount=50_000_00, payee_id=None, destination_account_id=savings["id"])
    assert response.status_code == 201
