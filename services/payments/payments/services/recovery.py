from datetime import timedelta

from django.utils import timezone

from payments.models import Payment
from payments.services import engine

# Give the request that started the payment time to finish it first
QUIET_FOR = timedelta(seconds=15)


def resume_payments():
    """Finish payments that a crash or an outage left half done. Returns how many finished."""
    stuck = Payment.objects.filter(
        status__in=engine.UNFINISHED, updated_at__lt=timezone.now() - QUIET_FOR
    ).order_by("created_at")
    finished = 0
    for payment in stuck.iterator():
        engine.advance(payment)
        finished += payment.status not in engine.UNFINISHED
    return finished
