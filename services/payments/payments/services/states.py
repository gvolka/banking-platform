"""The payment state machine. Every change of status goes through move_to."""

from django.db import transaction
from django.utils import timezone
from ledgerly_common.outbox.events import emit

from payments.models import Payment, PaymentEvent

S = Payment.Status

ALLOWED = {
    S.CREATED: {S.RISK_CHECK},
    S.RISK_CHECK: {S.HOLD_PLACED, S.IN_REVIEW, S.FAILED},
    S.IN_REVIEW: {S.HOLD_PLACED, S.REJECTED, S.FAILED},
    S.HOLD_PLACED: {S.POSTED, S.FAILED},
    S.POSTED: {S.REVERSED},
    # Nothing leaves these
    S.REVERSED: set(),
    S.REJECTED: set(),
    S.FAILED: set(),
}


# The steps in between are nobody else's business
ANNOUNCED = {S.IN_REVIEW, S.POSTED, S.REVERSED, S.REJECTED, S.FAILED}


class IllegalMove(Exception):
    """A bug in our code, never something a customer did."""


def create(**fields):
    with transaction.atomic():
        payment = Payment.objects.create(**fields)
        PaymentEvent.objects.create(payment=payment, to_status=payment.status)
    return payment


@transaction.atomic
def move_to(payment, status, *, reason="", actor="system", **changes):
    """Change the status, save any other changes and record the event, all or nothing.

    The update only matches if the status is still what we think it is. If someone else moved
    the payment first, nothing is written, and the caller carries on from the fresh status.
    Returns whether it was us who moved it.
    """
    before = payment.status
    if status not in ALLOWED[before]:
        raise IllegalMove(f"{before} -> {status}")
    moved = Payment.objects.filter(id=payment.id, status=before).update(
        status=status, updated_at=timezone.now(), **changes
    )
    payment.refresh_from_db()
    if moved:
        PaymentEvent.objects.create(
            payment=payment, from_status=before, to_status=status, reason=reason, actor=actor
        )
        if status in ANNOUNCED:
            _announce(payment)
    return bool(moved)


def _announce(payment):
    emit(
        "Payment" + payment.status.title().replace("_", ""),  # PaymentPosted, PaymentInReview...
        payment.id,
        customer_id=payment.customer_id,
        kind=payment.kind,
        amount_minor=payment.amount_minor,
        currency=payment.currency,
        failure_code=payment.failure_code,
        description=payment.source_text,
    )
