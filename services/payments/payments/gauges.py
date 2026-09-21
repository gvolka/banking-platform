from datetime import timedelta

from django.db.models import Count
from django.utils import timezone

from payments.models import Payment
from payments.services import engine


def collect():
    now = timezone.now()
    recent = Payment.objects.filter(created_at__gt=now - timedelta(days=1)).order_by()
    for row in recent.values("status", "kind").annotate(count=Count("id")):
        labels = {"status": row["status"], "kind": row["kind"]}
        yield "ledgerly_payments_last_day", "Payments in 24 hours by status", row["count"], labels
    waiting = Payment.objects.filter(status=Payment.Status.IN_REVIEW)
    yield "ledgerly_payments_in_review", "Payments waiting for a person", waiting.count()
    stuck = Payment.objects.filter(
        status__in=engine.UNFINISHED, updated_at__lt=now - timedelta(minutes=2)
    )
    yield "ledgerly_payments_stuck", "Payments unfinished for over two minutes", stuck.count()
