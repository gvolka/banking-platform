from ledgerly_common.http import Refused, Unavailable

from payments import clients
from payments.errors import (
    AccountNotFound,
    CurrencyMismatch,
    PayeeNotFound,
    SameAccount,
    TryAgainLater,
)
from payments.models import Payee


def prepare(*, customer_id, source_account_id, amount_minor, reference="", **destination):
    """Check a transfer request and return the fields for its Payment. Moves nothing."""
    source = _own_account(customer_id, source_account_id)
    if "payee_id" in destination:
        payee = Payee.objects.filter(id=destination["payee_id"], customer_id=customer_id).first()
        if payee is None:
            raise PayeeNotFound()
        to_id, to_number, to_currency = payee.account_id, payee.account_number, payee.currency
    else:
        account = _own_account(customer_id, destination["destination_account_id"])
        to_id, to_number, to_currency = (
            account["id"],
            account["account_number"],
            account["currency"],
        )

    if str(to_id) == source["id"]:
        raise SameAccount()
    if to_currency != source["currency"]:
        raise CurrencyMismatch()
    # Account numbers and not names, because this text goes in the ledger and can never be
    # erased, while a person has the right to have their name removed.
    ending = f" · {reference}" if reference else ""
    return {
        "customer_id": customer_id,
        "source_account_id": source["id"],
        "destination_account_id": to_id,
        "amount_minor": amount_minor,
        "currency": source["currency"],
        "between_own_accounts": "payee_id" not in destination,
        "source_text": f"To {to_number}{ending}",
        "destination_text": f"From {source['account_number']}{ending}",
    }


def _own_account(customer_id, account_id):
    try:
        account = clients.core.account(account_id)
    except Refused:
        raise AccountNotFound() from None
    except Unavailable:
        raise TryAgainLater() from None
    if account["customer_id"] != str(customer_id):
        raise AccountNotFound()
    return account
