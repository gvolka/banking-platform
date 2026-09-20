import calendar
import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from ledgerly_common.errors import DomainError

from payments.errors import TryAgainLater
from payments.models import StandingOrder
from payments.services import engine, states, transfers

log = logging.getLogger(__name__)


def create(*, customer_id, first_date, **fields):
    # The same checks a payment gets, so a mistake shows up now and not next month
    transfers.prepare(
        customer_id=customer_id,
        source_account_id=fields["source_account_id"],
        payee_id=fields["payee_id"],
        amount_minor=fields["amount_minor"],
    )
    return StandingOrder.objects.create(
        customer_id=customer_id, first_date=first_date, next_date=first_date, **fields
    )


def date_of(order, number):
    """When payment number 0, 1, 2... is due."""
    first = order.first_date
    if order.frequency == StandingOrder.Frequency.WEEKLY:
        return first + timedelta(weeks=number)
    months = first.month - 1 + number
    year, month = first.year + months // 12, months % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return first.replace(year=year, month=month, day=min(first.day, last_day))


def run_due():
    """Start a payment for each order that is due. Returns how many were started."""
    due = StandingOrder.objects.filter(
        status=StandingOrder.Status.ACTIVE, next_date__lte=timezone.localdate()
    )
    started = 0
    for order_id in due.values_list("id", flat=True):
        try:
            payment = _start(order_id)
        except TryAgainLater:
            continue  # still due, so the next run picks it up
        if payment:
            started += 1
            # If this gets interrupted, resume_payments finishes it like any other payment
            engine.advance(payment)
    return started


@transaction.atomic
def _start(order_id):
    """Create the payment and move the order on to its next date, both or neither."""
    order = (
        StandingOrder.objects.select_for_update(skip_locked=True, of=("self",))
        .filter(
            id=order_id,
            status=StandingOrder.Status.ACTIVE,
            next_date__lte=timezone.localdate(),
        )
        .first()
    )
    if order is None:
        return None  # another worker has it, or it was cancelled just now
    due_date = order.next_date
    order.payments_made += 1
    order.next_date = date_of(order, order.payments_made)
    order.save()
    try:
        fields = transfers.prepare(
            customer_id=order.customer_id,
            source_account_id=order.source_account_id,
            payee_id=order.payee_id,
            amount_minor=order.amount_minor,
            reference=order.reference,
        )
    except TryAgainLater:
        raise
    except DomainError as error:
        log.warning("skipped standing order %s: %s", order.id, error.code)
        return None
    return states.create(standing_order=order, due_date=due_date, **fields)
