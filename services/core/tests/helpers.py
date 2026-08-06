import uuid

from ledger.services.accounts import open_account
from ledger.services.journal import Line, post_journal


def customer_account(currency="GBP", name="Main"):
    return open_account(customer_id=uuid.uuid4(), currency=currency, name=name)


def move(source, destination, amount, *, key=None, type="adjustment"):
    entry, _ = post_journal(
        idem_key=key or str(uuid.uuid4()),
        type=type,
        lines=[Line(source.id, -amount), Line(destination.id, amount)],
    )
    return entry
