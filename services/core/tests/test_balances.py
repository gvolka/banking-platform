import threading

import pytest
from django.db import IntegrityError, close_old_connections, connection, transaction
from django.db.models import Sum
from ledger.errors import InsufficientFunds
from ledger.models import AccountBalance, Posting
from ledger.services.accounts import system_account

from tests.helpers import customer_account, move


def balance(account):
    return AccountBalance.objects.get(account=account).ledger_minor


@pytest.mark.django_db
def test_balances_follow_the_postings():
    alice, bob = customer_account(), customer_account()
    move(system_account("suspense", "GBP"), alice, 10_000)
    move(alice, bob, 5_000)
    assert (balance(alice), balance(bob)) == (5_000, 5_000)


@pytest.mark.django_db
def test_a_customer_can_not_spend_more_than_they_have():
    alice, bob = customer_account(), customer_account()
    move(system_account("suspense", "GBP"), alice, 100)
    with pytest.raises(InsufficientFunds):
        move(alice, bob, 101)
    assert (balance(alice), balance(bob)) == (100, 0)


@pytest.mark.django_db
def test_the_database_refuses_an_overdraft_too():
    alice = customer_account()
    with pytest.raises(IntegrityError, match="no_overdraft"), transaction.atomic():
        AccountBalance.objects.filter(account=alice).update(ledger_minor=-1)


def run_together(*jobs):
    """Run each job on its own thread and database connection, all released at once."""
    barrier, errors = threading.Barrier(len(jobs)), []

    def run(job):
        close_old_connections()
        try:
            barrier.wait()
            job()
        except Exception as error:
            errors.append(error)
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=[job]) for job in jobs]
    [thread.start() for thread in threads]
    [thread.join() for thread in threads]
    return errors


@pytest.mark.django_db(transaction=True)
def test_racing_transfers_can_not_overspend():
    alice, bob = customer_account(), customer_account()
    move(system_account("suspense", "GBP"), alice, 500)
    errors = run_together(*[lambda: move(alice, bob, 100)] * 12)
    assert len(errors) == 7
    assert all(isinstance(error, InsufficientFunds) for error in errors)
    assert (balance(alice), balance(bob)) == (0, 500)


@pytest.mark.django_db(transaction=True)
def test_opposite_transfers_do_not_deadlock():
    alice, bob = customer_account(), customer_account()
    bank = system_account("suspense", "GBP")
    move(bank, alice, 1_000)
    move(bank, bob, 1_000)
    jobs = [lambda: move(alice, bob, 10), lambda: move(bob, alice, 10)] * 6
    assert run_together(*jobs) == []
    assert (balance(alice), balance(bob)) == (1_000, 1_000)


@pytest.mark.django_db(transaction=True)
def test_racing_requests_with_one_key_post_once():
    alice, bank = customer_account(), system_account("suspense", "GBP")
    assert run_together(*[lambda: move(bank, alice, 100, key="same")] * 8) == []
    assert balance(alice) == 100
    assert Posting.objects.aggregate(total=Sum("amount_minor"))["total"] == 0
