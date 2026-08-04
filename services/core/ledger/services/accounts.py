from django.db import IntegrityError, transaction

from ledger.models import Account


def open_account(*, customer_id, currency, name):
    """Open a customer account, picking a new number in the rare case one is already taken."""
    for attempt in range(5):
        try:
            with transaction.atomic():
                return Account.objects.create(customer_id=customer_id, currency=currency, name=name)
        except IntegrityError:
            if attempt == 4:
                raise


def system_account(code, currency):
    """The bank's own account for a purpose, created the first time it is needed."""
    account, _ = Account.objects.get_or_create(
        kind=Account.Kind.SYSTEM,
        system_code=code,
        currency=currency,
        defaults={"name": Account.SystemCode(code).label},
    )
    return account
