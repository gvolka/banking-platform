from datetime import date, timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from payments.models import Payment, StandingOrder
from payments.services.standing_orders import date_of

from tests.helpers import ALICE

pytestmark = pytest.mark.django_db


@pytest.fixture
def order(api_as, mine, payee):
    def _order(amount=1_000, first_date=None, mfa_at=None, **changes):
        body = {
            "source_account_id": mine["id"],
            "payee_id": str(payee.id),
            "amount_minor": amount,
            "frequency": "monthly",
            "first_date": (first_date or timezone.localdate()).isoformat(),
        }
        return api_as(ALICE, mfa_at=mfa_at).post("/v1/standing-orders", body | changes)

    return _order


def test_it_pays_once_and_moves_to_the_next_date(order, core, bob):
    assert order().status_code == 201
    call_command("run_standing_orders")
    call_command("run_standing_orders")
    assert core.balances[bob["id"]] == 1_000
    saved = StandingOrder.objects.get()
    assert saved.next_date == date_of(saved, 1) > timezone.localdate()
    assert Payment.objects.get().standing_order == saved


def test_a_missed_payment_is_caught_up(order, core, bob):
    order(frequency="weekly")
    first = timezone.localdate() - timedelta(days=7)
    StandingOrder.objects.update(first_date=first, next_date=first)
    call_command("run_standing_orders")
    call_command("run_standing_orders")
    assert core.balances[bob["id"]] == 2_000


def test_the_31st_does_not_drift():
    order = StandingOrder(frequency="monthly", first_date=date(2027, 12, 31))
    assert [date_of(order, n) for n in range(4)] == [
        date(2027, 12, 31),
        date(2028, 1, 31),
        date(2028, 2, 29),
        date(2028, 3, 31),
    ]


def test_cancelled_orders_stop(order, api_as, core):
    url = f"/v1/standing-orders/{order().json()['id']}"
    assert api_as(ALICE).delete(url).status_code == 204
    assert api_as(ALICE).get("/v1/standing-orders").json() == []
    call_command("run_standing_orders")
    assert core.journals == {}


def test_it_waits_while_core_is_down(order, core):
    order()
    core.breaks = ["account:before"]
    call_command("run_standing_orders")
    assert not Payment.objects.exists()
    call_command("run_standing_orders")
    assert Payment.objects.get().status == "posted"


def test_bad_orders_are_refused_up_front(order, bob):
    assert order(first_date=timezone.localdate() - timedelta(days=1)).status_code == 400
    assert order(source_account_id=bob["id"]).status_code == 404
    assert order(amount=500_00).json()["error"]["code"] == "step_up_needed"
