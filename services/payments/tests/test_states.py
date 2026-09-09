import uuid

import pytest
from django.db import IntegrityError, transaction
from payments.models import Payment, PaymentEvent
from payments.services.states import ALLOWED, IllegalMove, move_to

from tests.helpers import make_payment

pytestmark = pytest.mark.django_db


def test_the_history_shows_every_step():
    payment = make_payment()
    move_to(payment, "risk_check")
    move_to(payment, "hold_placed", hold_id=uuid.uuid4())
    move_to(payment, "posted", journal_id=uuid.uuid4())
    assert [event.to_status for event in payment.events.all()] == [
        "created",
        "risk_check",
        "hold_placed",
        "posted",
    ]


@pytest.mark.parametrize("start", Payment.Status.values)
def test_only_the_drawn_arrows_are_allowed(start):
    payment = make_payment(status=start, journal_id=uuid.uuid4(), reversal_journal_id=uuid.uuid4())
    for status in set(Payment.Status.values) - ALLOWED[start]:
        with pytest.raises(IllegalMove):
            move_to(payment, status)


def test_only_one_of_two_workers_gets_to_move_it():
    payment = make_payment()
    stale_copy = Payment.objects.get(id=payment.id)
    assert move_to(payment, "risk_check") is True
    assert move_to(stale_copy, "risk_check") is False
    assert payment.events.count() == 2


def test_history_can_not_be_edited():
    make_payment()
    with pytest.raises(IntegrityError, match="append-only"), transaction.atomic():
        PaymentEvent.objects.update(reason="nothing to see here")


def test_a_posted_payment_must_have_a_journal():
    with pytest.raises(IntegrityError), transaction.atomic():
        make_payment(status="posted")
