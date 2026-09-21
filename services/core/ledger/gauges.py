from django.utils import timezone

from ledger.models import Reconciliation


def collect():
    last = Reconciliation.objects.first()
    if last:
        age = (timezone.now() - last.ran_at).total_seconds()
        yield "ledgerly_books_balance", "1 if the last reconciliation was clean", int(last.ok)
        yield "ledgerly_books_checked_seconds_ago", "Time since the last reconciliation", age
        yield "ledgerly_postings", "Postings in the ledger", last.postings_checked
