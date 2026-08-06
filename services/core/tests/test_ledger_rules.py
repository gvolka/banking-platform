"""These go around the application code on purpose: the database has to say no by itself."""

import uuid

import pytest
from django.db import IntegrityError, connection, transaction
from ledger.models import JournalEntry, Posting

from tests.helpers import customer_account, move


def raw_entry(*amounts):
    entry = JournalEntry.objects.create(
        type="adjustment", idem_key=str(uuid.uuid4()), request_hash="x"
    )
    for amount in amounts:
        Posting.objects.create(
            journal=entry, account=customer_account(), amount_minor=amount, currency="GBP"
        )


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("amounts", [(), (100,), (100, -99), (100, 100, -100)])
def test_commit_fails_when_an_entry_does_not_balance(amounts):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            raw_entry(*amounts)
    assert not JournalEntry.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_commit_works_when_an_entry_balances():
    with transaction.atomic():
        raw_entry(100, 50, -150)
    assert Posting.objects.count() == 3


@pytest.mark.django_db
@pytest.mark.parametrize("table", ["ledger_journalentry", "ledger_posting"])
@pytest.mark.parametrize("sql", ["UPDATE {} SET description = 'x'", "DELETE FROM {}"])
def test_history_can_not_be_edited(table, sql):
    from ledger.services.accounts import system_account

    move(system_account("suspense", "GBP"), customer_account(), 100)
    with pytest.raises(IntegrityError, match="append-only"), transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(sql.format(table))


@pytest.mark.django_db
def test_history_can_not_be_truncated():
    with connection.cursor() as cursor:
        cursor.execute("ALTER TABLE ledger_posting ENABLE TRIGGER ledger_posting_no_truncate")
        with pytest.raises(IntegrityError, match="append-only"), transaction.atomic():
            cursor.execute("TRUNCATE ledger_posting")
