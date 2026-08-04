import uuid

import pytest
from django.db import IntegrityError, transaction
from ledger.models import Account
from ledger.services.accounts import open_account, system_account

pytestmark = pytest.mark.django_db


def test_open_account_gets_an_eight_digit_number():
    account = open_account(customer_id=uuid.uuid4(), currency="GBP", name="Main")
    assert len(account.account_number) == 8
    assert account.status == Account.Status.ACTIVE


def test_open_account_retries_when_the_number_is_taken(monkeypatch):
    numbers = iter(["11111111", "11111111", "22222222"])
    field = Account._meta.get_field("account_number")
    monkeypatch.setattr(field, "default", lambda: next(numbers))
    monkeypatch.setattr(field, "_get_default", lambda: next(numbers), raising=False)
    first = open_account(customer_id=uuid.uuid4(), currency="GBP", name="One")
    second = open_account(customer_id=uuid.uuid4(), currency="GBP", name="Two")
    assert (first.account_number, second.account_number) == ("11111111", "22222222")


def test_system_account_is_created_once_per_currency():
    assert system_account("fees", "GBP") == system_account("fees", "GBP")
    assert system_account("fees", "GBP") != system_account("fees", "EUR")


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "customer", "customer_id": None},
        {"kind": "system", "customer_id": uuid.uuid4(), "system_code": "fees"},
        {"kind": "customer", "customer_id": uuid.uuid4(), "currency": "XXX"},
    ],
)
def test_database_refuses_a_bad_account(fields):
    with pytest.raises(IntegrityError), transaction.atomic():
        Account.objects.create(**{"name": "Bad", "currency": "GBP"} | fields)
