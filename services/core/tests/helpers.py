import uuid

from ledger.services.accounts import open_account


def customer_account(currency="GBP", name="Main"):
    return open_account(customer_id=uuid.uuid4(), currency=currency, name=name)
