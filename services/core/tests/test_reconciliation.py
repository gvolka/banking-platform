import uuid

import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from ledger.models import AccountBalance
from ledger.services.accounts import system_account
from ledger.services.holds import place_hold
from ledger.services.reconciliation import reconcile

from tests.helpers import customer_account, move

pytestmark = pytest.mark.django_db


@pytest.fixture
def alice():
    account = customer_account()
    entry = move(system_account("suspense", "GBP"), account, 1_000)
    place_hold(
        idem_key="h",
        account_id=account.id,
        customer_id=account.customer_id,
        amount_minor=100,
        expires_in=60,
    )
    account.entry = entry
    return account


def checks(result):
    return {problem["check"] for problem in result.problems}


def test_healthy_books(alice, capsys):
    call_command("reconcile")
    assert "the books balance (2 postings)" in capsys.readouterr().out


def test_a_wrong_balance_is_found(alice):
    AccountBalance.objects.filter(account=alice).update(ledger_minor=1_001, held_minor=99)
    assert checks(reconcile()) == {"balance_differs_from_postings", "held_differs_from_holds"}
    with pytest.raises(CommandError):
        call_command("reconcile")


def test_a_posting_slipped_past_the_triggers_is_found(alice):
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("ALTER TABLE ledger_posting DISABLE TRIGGER USER")
        cursor.execute(
            "INSERT INTO ledger_posting"
            " (journal_id, account_id, amount_minor, currency, description, created_at)"
            " VALUES (%s, %s, 5, 'GBP', '', now())",
            [alice.entry.id, alice.id],
        )
        cursor.execute("ALTER TABLE ledger_posting ENABLE TRIGGER USER")
    assert checks(reconcile()) == {
        "currency_does_not_sum_to_zero",
        "journal_does_not_sum_to_zero",
        "balance_differs_from_postings",
    }


def test_admins_can_see_and_run_it(api_as, alice):
    admin = api_as(uuid.uuid4(), role="admin", mfa=True)
    assert admin.post("/v1/admin/reconciliation").json()["ok"] is True
    assert len(admin.get("/v1/admin/reconciliation").json()) == 1
    assert api_as(alice.customer_id).get("/v1/admin/reconciliation").status_code == 403
