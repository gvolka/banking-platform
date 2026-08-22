from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone
from ledger.errors import (
    AccountNotFound,
    HoldNotActive,
    IdempotencyConflict,
    InsufficientFunds,
)
from ledger.models import AccountBalance, Hold
from ledger.services.accounts import system_account
from ledger.services.holds import expire_holds, place_hold, release_hold
from ledger.services.journal import Line, post_journal

from tests.helpers import customer_account, move
from tests.test_balances import run_together

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice():
    account = customer_account()
    move(system_account("suspense", "GBP"), account, 1_000)
    return account


def hold(account, amount, key="h", **options):
    options = {"customer_id": account.customer_id, "expires_in": 60} | options
    return place_hold(idem_key=key, account_id=account.id, amount_minor=amount, **options)[0]


def pay(alice, bob, amount, hold_id, key="p"):
    lines = [Line(alice.id, -amount), Line(bob.id, amount)]
    return post_journal(idem_key=key, type="transfer", lines=lines, hold_id=hold_id)


def balances(account):
    balance = AccountBalance.objects.get(account=account)
    return balance.ledger_minor, balance.available_minor


def test_a_hold_lowers_what_can_be_spent_but_not_the_balance(alice):
    hold(alice, 700)
    assert balances(alice) == (1_000, 300)
    with pytest.raises(InsufficientFunds):
        hold(alice, 301, key="h2")
    with pytest.raises(InsufficientFunds):
        move(alice, customer_account(), 301)


def test_capture_pays_and_uses_up_the_hold(alice):
    bob, held = customer_account(), hold(alice, 700)
    entry, _ = pay(alice, bob, 700, held.id)
    held.refresh_from_db()
    assert (held.status, held.journal) == ("captured", entry)
    assert (balances(alice), balances(bob)) == ((300, 300), (700, 700))

    assert pay(alice, bob, 700, held.id) == (entry, False)  # a retry
    with pytest.raises(HoldNotActive):
        pay(alice, bob, 700, held.id, key="other")
    with pytest.raises(HoldNotActive):
        release_hold(held)


def test_release_gives_the_money_back_once(alice):
    held = hold(alice, 700)
    release_hold(held)
    release_hold(held)
    assert balances(alice) == (1_000, 1_000)


def test_the_same_key_holds_once(alice):
    assert hold(alice, 100) == hold(alice, 100)
    assert balances(alice) == (1_000, 900)
    with pytest.raises(IdempotencyConflict):
        hold(alice, 101)


def test_only_the_owner_can_hold(alice):
    with pytest.raises(AccountNotFound):
        hold(alice, 1, customer_id=customer_account().customer_id)


def test_expired_holds_are_released(alice):
    held = hold(alice, 700)
    assert expire_holds() == 0
    Hold.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert expire_holds() == 1
    assert balances(alice) == (1_000, 1_000)
    with pytest.raises(HoldNotActive):
        pay(alice, customer_account(), 700, held.id)


def test_the_database_refuses_to_hold_more_than_the_balance(alice):
    with pytest.raises(IntegrityError, match="no_overdraft"), transaction.atomic():
        AccountBalance.objects.filter(account=alice).update(held_minor=1_001)


@pytest.mark.django_db(transaction=True)
def test_racing_holds_can_not_overcommit(alice):
    jobs = [lambda n=n: hold(alice, 300, key=f"h{n}") for n in range(10)]
    assert len(run_together(*jobs)) == 7
    assert balances(alice) == (1_000, 100)


def test_hold_and_capture_over_the_api(service_api, alice):
    body = {"idem_key": "h", "account_id": str(alice.id), "amount_minor": 400}
    body["customer_id"] = str(alice.customer_id)
    first, again = (service_api.post("/internal/holds", body) for _ in range(2))
    assert (first.status_code, again.status_code) == (201, 200)
    released = service_api.post(f"/internal/holds/{first.json()['id']}/release")
    assert released.json()["status"] == "released"
