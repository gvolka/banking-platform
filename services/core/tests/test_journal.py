import pytest
from django.db.models import Sum
from ledger.errors import (
    AccountNotActive,
    AccountNotFound,
    AlreadyReversed,
    IdempotencyConflict,
    InvalidJournal,
)
from ledger.models import JournalEntry, Posting
from ledger.services.accounts import system_account
from ledger.services.journal import Line, post_journal, reverse_journal

from tests.helpers import customer_account, move

pytestmark = pytest.mark.django_db


@pytest.fixture
def bank():
    return system_account("suspense", "GBP")


def total(account):
    return account.postings.aggregate(total=Sum("amount_minor"))["total"] or 0


def test_a_transfer_writes_two_postings_that_sum_to_zero(bank):
    alice = customer_account()
    entry = move(bank, alice, 5000)
    assert sorted(entry.postings.values_list("amount_minor", flat=True)) == [-5000, 5000]


@pytest.mark.parametrize("amounts", [[-100, 99], [100], [], [0, 0]])
def test_unbalanced_entries_are_refused_and_leave_nothing_behind(bank, amounts):
    lines = [Line(bank.id, amount) for amount in amounts]
    with pytest.raises(InvalidJournal):
        post_journal(idem_key="k", type="adjustment", lines=lines)
    assert not JournalEntry.objects.exists()


def test_each_currency_must_balance_on_its_own():
    pounds, euros = customer_account("GBP"), customer_account("EUR")
    with pytest.raises(InvalidJournal):
        move(pounds, euros, 100)


def test_the_same_key_posts_once(bank):
    alice = customer_account()
    assert move(bank, alice, 100, key="k") == move(bank, alice, 100, key="k")
    assert Posting.objects.count() == 2


def test_the_same_key_with_other_details_is_a_conflict(bank):
    alice = customer_account()
    move(bank, alice, 100, key="k")
    with pytest.raises(IdempotencyConflict):
        move(bank, alice, 101, key="k")


def test_unknown_account(bank):
    ghost = customer_account()
    ghost.id = "00000000-0000-0000-0000-000000000000"
    with pytest.raises(AccountNotFound):
        move(bank, ghost, 100)


def test_a_reversal_mirrors_the_entry_once(bank):
    alice = customer_account()
    entry = move(bank, alice, 700)
    reversal, _ = reverse_journal(entry=entry, idem_key="r1")
    assert reversal.reverses == entry
    assert total(alice) == 0
    with pytest.raises(AlreadyReversed):
        reverse_journal(entry=entry, idem_key="r2")
    with pytest.raises(InvalidJournal):
        reverse_journal(entry=reversal, idem_key="r3")


def test_a_frozen_account_can_be_paid_but_can_not_pay(bank):
    alice = customer_account()
    move(bank, alice, 100)
    alice.status = "frozen"
    alice.save()
    move(bank, alice, 100)
    with pytest.raises(AccountNotActive):
        move(alice, bank, 100)


def test_a_closed_account_can_not_be_paid(bank):
    alice = customer_account()
    alice.status = "closed"
    alice.save()
    with pytest.raises(AccountNotActive):
        move(bank, alice, 100)
