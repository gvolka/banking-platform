import uuid

import pytest
from django.db import IntegrityError, transaction
from ledger.models import JournalEntry, Posting
from ledger.services.accounts import system_account
from ledger.services.journal import reverse_journal

from tests.helpers import customer_account, move

pytestmark = pytest.mark.django_db


def entry(**fields):
    fields = {"type": "adjustment", "idem_key": str(uuid.uuid4()), "request_hash": "x"} | fields
    return JournalEntry.objects.create(**fields)


def test_a_posting_must_use_its_accounts_currency():
    account = customer_account("GBP")
    with pytest.raises(IntegrityError, match="posting_currency_matches_account"):
        with transaction.atomic():
            Posting.objects.create(journal=entry(), account=account, amount_minor=1, currency="EUR")


def test_a_posting_can_not_be_zero():
    with pytest.raises(IntegrityError, match="posting_not_zero"), transaction.atomic():
        Posting.objects.create(
            journal=entry(), account=customer_account(), amount_minor=0, currency="GBP"
        )


def test_an_entry_can_only_be_reversed_once():
    original = move(system_account("suspense", "GBP"), customer_account(), 100)
    reverse_journal(entry=original, idem_key="r")
    with pytest.raises(IntegrityError), transaction.atomic():
        entry(type="reversal", reverses=original)
