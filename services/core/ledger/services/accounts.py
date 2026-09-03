from django.db import IntegrityError, transaction

from ledger.errors import AccountNotActive, AccountNotFound, TooManyAccounts
from ledger.models import Account, AccountBalance

MAX_ACCOUNTS_PER_CUSTOMER = 10


def open_account(*, customer_id, currency, name):
    """Open a customer account, picking a new number in the rare case one is already taken."""
    for attempt in range(5):
        try:
            with transaction.atomic():
                account = Account.objects.create(
                    customer_id=customer_id, currency=currency, name=name
                )
                AccountBalance.objects.create(account=account)
                return account
        except IntegrityError:
            if attempt == 4:
                raise


def open_customer_account(*, customer_id, currency, name):
    """Open an account because the customer asked, up to a sensible number of them."""
    owned = Account.objects.filter(customer_id=customer_id).exclude(status=Account.Status.CLOSED)
    if owned.count() >= MAX_ACCOUNTS_PER_CUSTOMER:
        raise TooManyAccounts()
    return open_account(customer_id=customer_id, currency=currency, name=name)


def system_account(code, currency):
    """The bank's own account for a purpose, created the first time it is needed."""
    with transaction.atomic():
        account, _ = Account.objects.get_or_create(
            kind=Account.Kind.SYSTEM,
            system_code=code,
            currency=currency,
            defaults={"name": Account.SystemCode(code).label},
        )
        AccountBalance.objects.get_or_create(account=account, defaults={"allow_negative": True})
    return account


def lock_balances(account_ids):
    """Lock these balances, and return them by account id.

    Always in account id order: two transfers going opposite ways between the same accounts
    then queue up behind each other instead of deadlocking. The accounts are locked as well,
    so a freeze can't slip in between the status check and the posting.
    """
    balances = (
        AccountBalance.objects.select_for_update(of=("self", "account"), no_key=True)
        .select_related("account")
        .filter(account_id__in=set(account_ids))
        .order_by("account_id")
    )
    return {str(balance.account_id): balance for balance in balances}


@transaction.atomic
def set_frozen(account_id, frozen):
    """Stop money leaving an account, or allow it again. Money can still come in."""
    balance = lock_balances([account_id]).get(str(account_id))
    if balance is None or balance.account.kind != Account.Kind.CUSTOMER:
        raise AccountNotFound()
    account = balance.account
    before, after = Account.Status.ACTIVE, Account.Status.FROZEN
    if not frozen:
        before, after = after, before
    if account.status != before:
        raise AccountNotActive(f"This account is {account.status}.", status=account.status)
    account.status = after
    account.save()
    return account
