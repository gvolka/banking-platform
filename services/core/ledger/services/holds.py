from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from ledger.errors import (
    AccountNotActive,
    AccountNotFound,
    HoldNotActive,
    IdempotencyConflict,
    InsufficientFunds,
)
from ledger.models import Account, Hold
from ledger.services.accounts import lock_balances

# The balance row is always locked before the hold, so two of these can't deadlock.


def place_hold(*, idem_key, account_id, customer_id, amount_minor, expires_in):
    """Set money aside, exactly once per idem_key. Returns (hold, created)."""
    with transaction.atomic():
        balance = _lock_balance(account_id)
        existing = Hold.objects.filter(idem_key=idem_key).first()
        if existing:
            if (existing.account_id, existing.amount_minor) != (balance.account_id, amount_minor):
                raise IdempotencyConflict()
            return existing, False

        if str(balance.account.customer_id) != str(customer_id):
            raise AccountNotFound()
        if balance.account.status != Account.Status.ACTIVE:
            raise AccountNotActive(status=balance.account.status)
        if balance.available_minor < amount_minor:
            raise InsufficientFunds()

        balance.held_minor += amount_minor
        balance.version += 1
        balance.save()
        try:
            with transaction.atomic():
                hold = Hold.objects.create(
                    idem_key=idem_key,
                    account=balance.account,
                    amount_minor=amount_minor,
                    expires_at=timezone.now() + timedelta(seconds=expires_in),
                )
        except IntegrityError:
            # Someone used this key for a different account at the same moment
            raise IdempotencyConflict() from None
        return hold, True


@transaction.atomic
def release_hold(hold, *, status=Hold.Status.RELEASED):
    """Give the money back. Releasing twice is fine; releasing a captured hold is not."""
    balance = _lock_balance(hold.account_id)
    hold = Hold.objects.select_for_update().get(id=hold.id)
    if hold.status == Hold.Status.CAPTURED:
        raise HoldNotActive()
    if hold.status == Hold.Status.ACTIVE:
        _take_off(balance, hold)
        balance.version += 1
        balance.save()
        hold.status = status
        hold.save()
    return hold


def capture_hold(hold_id, *, entry, balances):
    """Turn a hold into the payment it was for. Called with the balances already locked."""
    hold = Hold.objects.select_for_update().filter(id=hold_id).first()
    if hold is None or hold.status != Hold.Status.ACTIVE or str(hold.account_id) not in balances:
        raise HoldNotActive()
    _take_off(balances[str(hold.account_id)], hold)
    hold.status = Hold.Status.CAPTURED
    hold.journal = entry
    hold.save()


def expire_holds():
    """Release holds whose payment never finished, so nobody's money stays stuck."""
    expired = Hold.objects.filter(status=Hold.Status.ACTIVE, expires_at__lt=timezone.now())
    count = 0
    for hold in expired.iterator():
        try:
            count += release_hold(hold, status=Hold.Status.EXPIRED).status == Hold.Status.EXPIRED
        except HoldNotActive:
            pass  # it was captured just now, which is the better outcome
    return count


def _lock_balance(account_id):
    balance = lock_balances([account_id]).get(str(account_id))
    if balance is None:
        raise AccountNotFound()
    return balance


def _take_off(balance, hold):
    balance.held_minor -= hold.amount_minor
