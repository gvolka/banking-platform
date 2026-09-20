"""Takes a payment from wherever it is to wherever it can get.

Every step can be repeated. The ids sent to core banking are made from the payment's own id,
so if we crash after core moved the money but before we wrote that down, doing the step again
finds the same hold or journal entry instead of making another.
"""

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from ledgerly_common.http import Refused, Unavailable

from payments import clients
from payments.errors import NotInReview, NotPosted, TryAgainLater
from payments.models import Payment
from payments.services import fx
from payments.services.risk import over_daily_limit, reasons_to_review
from payments.services.states import move_to

S = Payment.Status
# Longer than every call to core can take with all its retries
LEASE = timedelta(seconds=60)


def advance(payment):
    """Run the payment until it is finished, needs a person, or core can't be reached.

    Returns False if someone else is already working on it.
    """
    if not _take_lease(payment):
        return False
    try:
        while step := STEPS.get(payment.status):
            step(payment)
    except Unavailable:
        pass  # it stays where it is, and the recovery job will carry on from there
    finally:
        Payment.objects.filter(id=payment.id).update(leased_until=None)
    return True


def approve(payment, *, actor, reason):
    """A person looked at a held-back payment and it can go ahead."""
    if payment.status != S.IN_REVIEW:
        raise NotInReview()
    try:
        _place_hold(payment, actor=actor, reason=reason)
    except Unavailable:
        raise TryAgainLater() from None
    advance(payment)


def reject(payment, *, actor, reason):
    if payment.status != S.IN_REVIEW or not move_to(
        payment, S.REJECTED, actor=actor, reason=reason, failure_code="rejected"
    ):
        raise NotInReview()


def reverse(payment, *, actor, reason):
    """Give the money back with a new journal entry. The original stays in the ledger."""
    if payment.status != S.POSTED:
        raise NotPosted()
    try:
        journal = clients.core.reverse_journal(payment.journal_id, idem_key=f"reverse:{payment.id}")
    except Unavailable:
        raise TryAgainLater() from None
    # A refusal, such as the money being spent already, goes back to the admin as it is
    move_to(payment, S.REVERSED, actor=actor, reason=reason, reversal_journal_id=journal["id"])


def _take_lease(payment):
    now = timezone.now()
    free = Q(leased_until=None) | Q(leased_until__lt=now)
    taken = Payment.objects.filter(free, id=payment.id).update(leased_until=now + LEASE)
    payment.refresh_from_db()
    return bool(taken)


def _start(payment):
    move_to(payment, S.RISK_CHECK)


def _check_risk(payment):
    if over_daily_limit(payment):
        move_to(payment, S.FAILED, failure_code="daily_limit_reached")
    elif reasons := reasons_to_review(payment):
        move_to(payment, S.IN_REVIEW, reason=", ".join(reasons))
    else:
        _place_hold(payment)


def _place_hold(payment, **approval):
    try:
        hold = clients.core.place_hold(
            idem_key=f"hold:{payment.id}",
            account_id=str(payment.source_account_id),
            customer_id=str(payment.customer_id),
            amount_minor=payment.amount_minor,
        )
    except Refused as refusal:
        move_to(payment, S.FAILED, reason=str(refusal.detail), failure_code=refusal.code)
    else:
        move_to(payment, S.HOLD_PLACED, hold_id=hold["id"], **approval)


def _post(payment):
    try:
        journal = clients.core.post_journal(
            idem_key=f"post:{payment.id}",
            type=payment.kind,
            hold_id=str(payment.hold_id),
            lines=_lines(payment),
        )
    except Refused as refusal:
        clients.core.release_hold(payment.hold_id)
        move_to(payment, S.FAILED, reason=str(refusal.detail), failure_code=refusal.code)
    else:
        move_to(payment, S.POSTED, journal_id=journal["id"])


def _lines(payment):
    if payment.kind == Payment.Kind.FX:
        return fx.journal_lines(payment)
    return [
        {
            "account_id": str(payment.source_account_id),
            "amount_minor": -payment.amount_minor,
            "description": payment.source_text,
        },
        {
            "account_id": str(payment.destination_account_id),
            "amount_minor": payment.amount_minor,
            "description": payment.destination_text,
        },
    ]


# In these the payment is still ours to finish
UNFINISHED = {S.CREATED, S.RISK_CHECK, S.HOLD_PLACED}
STEPS = {S.CREATED: _start, S.RISK_CHECK: _check_risk, S.HOLD_PLACED: _post}
