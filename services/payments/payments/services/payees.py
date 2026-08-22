from django.db import IntegrityError, transaction
from ledgerly_common.http import Refused, Unavailable

from payments import clients
from payments.errors import NameMismatch, PayeeExists, PayeeNotFound, TryAgainLater
from payments.models import Payee


def check(*, name, sort_code, account_number):
    """Confirmation of Payee. Returns (account, name check, suggested name)."""
    try:
        account = clients.core.find_account(sort_code, account_number)
    except Refused:
        raise PayeeNotFound() from None
    except Unavailable:
        raise TryAgainLater() from None
    try:
        answer = clients.identity.match_name(account["customer_id"], name)
    except (Refused, Unavailable):
        # Say so and let the customer decide, rather than block every new payee
        return account, Payee.NameCheck.UNAVAILABLE, ""
    return account, answer["result"], answer["name"]


def add(*, customer_id, name, sort_code, account_number, accept_mismatch=False):
    account, name_check, suggested = check(
        name=name, sort_code=sort_code, account_number=account_number
    )
    if name_check != Payee.NameCheck.MATCH and not accept_mismatch:
        raise NameMismatch(name_check=name_check, suggested_name=suggested)
    try:
        with transaction.atomic():
            return Payee.objects.create(
                customer_id=customer_id,
                name=name,
                sort_code=sort_code,
                account_number=account_number,
                account_id=account["id"],
                currency=account["currency"],
                name_check=name_check,
            )
    except IntegrityError:
        raise PayeeExists() from None
