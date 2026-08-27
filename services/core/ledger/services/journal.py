import hashlib
import json
from collections import defaultdict
from dataclasses import asdict, dataclass

from django.db import IntegrityError, transaction
from ledgerly_common.outbox.events import emit

from ledger.errors import (
    AccountNotActive,
    AccountNotFound,
    AlreadyReversed,
    IdempotencyConflict,
    InsufficientFunds,
    InvalidJournal,
)
from ledger.models import Account, JournalEntry, Posting
from ledger.services.accounts import lock_balances
from ledger.services.holds import capture_hold


@dataclass(frozen=True)
class Line:
    account_id: str
    amount_minor: int
    description: str = ""


def post_journal(*, idem_key, type, lines, description="", reverses=None, hold_id=None):
    """Write one balanced entry, exactly once per idem_key. Returns (entry, created)."""
    lines = [Line(str(line.account_id), line.amount_minor, line.description) for line in lines]
    request_hash = _hash(type, lines, description, reverses, hold_id)

    with transaction.atomic():
        # Claim the key first. A second request with the same key waits here on the unique
        # index until the first commits, then finds the finished entry below.
        try:
            with transaction.atomic():
                entry = JournalEntry.objects.create(
                    idem_key=idem_key,
                    request_hash=request_hash,
                    type=type,
                    description=description,
                    reverses=reverses,
                )
        except IntegrityError:
            existing = JournalEntry.objects.filter(idem_key=idem_key).first()
            if existing is None:
                raise AlreadyReversed() from None
            if existing.request_hash != request_hash:
                raise IdempotencyConflict() from None
            return existing, False

        balances = _lock(lines)
        accounts = {account_id: balance.account for account_id, balance in balances.items()}
        _check_balanced(lines, accounts)
        _check_usable(entry, lines, accounts)
        Posting.objects.bulk_create(
            Posting(
                journal=entry,
                account=accounts[line.account_id],
                amount_minor=line.amount_minor,
                currency=accounts[line.account_id].currency,
                description=line.description,
            )
            for line in lines
        )
        if hold_id:
            capture_hold(hold_id, entry=entry, balances=balances)
        _apply(lines, balances)
        _announce(entry, lines, accounts)
        return entry, True


def reverse_journal(*, entry, idem_key, description=""):
    """Undo an entry by posting its mirror image. The original is never touched."""
    if entry.type == JournalEntry.Type.REVERSAL:
        raise InvalidJournal("A reversal can't be reversed.")
    lines = [
        Line(posting.account_id, -posting.amount_minor, f"Reversal: {posting.description}"[:140])
        for posting in entry.postings.order_by("id")
    ]
    return post_journal(
        idem_key=idem_key,
        type=JournalEntry.Type.REVERSAL,
        lines=lines,
        description=description,
        reverses=entry,
    )


def _hash(type, lines, description, reverses, hold_id):
    body = [type, [asdict(line) for line in lines], description, str(reverses and reverses.id)]
    if hold_id:
        body.append(str(hold_id))
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def _lock(lines):
    balances = lock_balances(line.account_id for line in lines)
    for line in lines:
        if line.account_id not in balances:
            raise AccountNotFound(account_id=line.account_id)
    return balances


def _check_balanced(lines, accounts):
    if len(lines) < 2:
        raise InvalidJournal("An entry needs at least two postings.")
    if any(line.amount_minor == 0 for line in lines):
        raise InvalidJournal("A posting can't be zero.")
    totals = defaultdict(int)
    for line in lines:
        totals[accounts[line.account_id].currency] += line.amount_minor
    if any(totals.values()):
        raise InvalidJournal("The postings must sum to zero in each currency.", totals=totals)


def _check_usable(entry, lines, accounts):
    """Frozen accounts can still be paid but can't pay out. Closed accounts can do neither.

    A reversal is the bank correcting itself, so it may take money back from a frozen account.
    """
    for line in lines:
        status = accounts[line.account_id].status
        blocked = status == Account.Status.CLOSED or (
            status == Account.Status.FROZEN
            and line.amount_minor < 0
            and entry.type != JournalEntry.Type.REVERSAL
        )
        if blocked:
            raise AccountNotActive(account_id=line.account_id, status=status)


def _apply(lines, balances):
    for line in lines:
        balances[line.account_id].ledger_minor += line.amount_minor
    for balance in balances.values():
        if balance.available_minor < 0 and not balance.allow_negative:
            raise InsufficientFunds(account_id=str(balance.account_id))
        balance.version += 1
        balance.save()


def _announce(entry, lines, accounts):
    emit(
        "JournalPosted",
        entry.id,
        type=entry.type,
        reverses_id=entry.reverses_id,
        lines=[
            {
                "account_id": line.account_id,
                "account_number": accounts[line.account_id].account_number,
                "customer_id": accounts[line.account_id].customer_id,
                "amount_minor": line.amount_minor,
                "currency": accounts[line.account_id].currency,
                "description": line.description,
            }
            for line in lines
        ],
    )
