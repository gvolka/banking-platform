"""Simple fraud rules. A payment that trips one waits for a person to look at it."""

from datetime import timedelta

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from payments.models import Payment

GONE = [Payment.Status.FAILED, Payment.Status.REJECTED, Payment.Status.REVERSED]


def over_daily_limit(payment):
    """Whether this would take the customer past what they may send in 24 hours.

    Each payment is saved before this check and counts every other one, so of two sent at the
    same moment at least one sees the other. They can't both slip under the limit.
    """
    if payment.between_own_accounts:
        return False
    sent = _recent(payment, timedelta(days=1)).aggregate(total=Sum("amount_minor"))["total"] or 0
    return sent + payment.amount_minor > settings.DAILY_LIMIT_MINOR


def reasons_to_review(payment):
    if payment.between_own_accounts:
        return []
    reasons = []
    if payment.amount_minor >= settings.REVIEW_AMOUNT_MINOR:
        reasons.append("large_amount")
    if _recent(payment, timedelta(minutes=10)).count() >= settings.REVIEW_PAYMENTS_IN_10_MIN:
        reasons.append("many_payments")
    return reasons


def _recent(payment, period):
    return (
        Payment.objects.filter(
            customer_id=payment.customer_id,
            currency=payment.currency,
            between_own_accounts=False,
            created_at__gt=timezone.now() - period,
        )
        .exclude(id=payment.id)
        .exclude(status__in=GONE)
    )
