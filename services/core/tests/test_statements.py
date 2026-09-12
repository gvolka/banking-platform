import uuid
from datetime import UTC, datetime
from unittest import mock

import pytest
from ledger.services.accounts import open_account, system_account
from ledger.services.journal import Line, post_journal
from ledger.services.statements import pounds

pytestmark = pytest.mark.django_db
ALICE = uuid.uuid4()


@pytest.fixture
def account():
    return open_account(customer_id=ALICE, currency="GBP", name="Main")


@pytest.fixture
def post(account):
    def _post(when, amount, text):
        bank = system_account("suspense", "GBP")
        lines = [Line(bank.id, -amount, text), Line(account.id, amount, text)]
        with mock.patch("django.utils.timezone.now", return_value=when):
            post_journal(idem_key=str(uuid.uuid4()), type="adjustment", lines=lines)

    return _post


@pytest.fixture
def history(post):
    post(datetime(2026, 5, 20, 12, tzinfo=UTC), 10_000, "Salary")
    # Still 31 May in UTC, already 1 June in London
    post(datetime(2026, 5, 31, 23, 30, tzinfo=UTC), -1_005, "To 10002222 · Midnight snack")
    post(datetime(2026, 6, 10, 9, tzinfo=UTC), -5, "To 10002222 · Gum, mint")
    post(datetime(2026, 7, 1, 9, tzinfo=UTC), -1, "To 10002222 · July")


def test_csv_has_a_running_balance_and_london_months(api_as, account, history):
    response = api_as(ALICE).get(f"/v1/accounts/{account.id}/statements/2026-06.csv")
    assert response.content.decode("utf-8-sig").splitlines() == [
        "Date,Description,Amount,Balance,Currency",
        "2026-06-01,To 10002222 · Midnight snack,-10.05,89.95,GBP",
        '2026-06-10,"To 10002222 · Gum, mint",-0.05,89.90,GBP',
    ]


def test_pdf(api_as, account, history):
    response = api_as(ALICE).get(f"/v1/accounts/{account.id}/statements/2026-06.pdf")
    assert response.content.startswith(b"%PDF")
    assert "2026-06.pdf" in response.headers["Content-Disposition"]


@pytest.mark.parametrize("name", ["2026-13.pdf", "2026-06.exe"])
def test_no_such_statement(api_as, account, name):
    assert api_as(ALICE).get(f"/v1/accounts/{account.id}/statements/{name}").status_code == 404


def test_statements_are_private(api_as, account):
    url = f"/v1/accounts/{account.id}/statements/2026-06.pdf"
    assert api_as(uuid.uuid4()).get(url).status_code == 404


@pytest.mark.parametrize(
    ("query", "count"),
    [
        ("q=snack", 1),
        ("q=100%25", 0),
        ("direction=in", 1),
        ("direction=out", 3),
        ("since=2026-06-01&until=2026-06-10", 2),
    ],
)
def test_search(api_as, account, history, query, count):
    response = api_as(ALICE).get(f"/v1/accounts/{account.id}/transactions?{query}")
    assert len(response.json()["results"]) == count


def test_bad_search(api_as, account):
    url = f"/v1/accounts/{account.id}/transactions?since=yesterday"
    assert api_as(ALICE).get(url).status_code == 400


@pytest.mark.parametrize(
    ("minor", "text"), [(0, "0.00"), (5, "0.05"), (-5, "-0.05"), (-1_050, "-10.50")]
)
def test_pounds(minor, text):
    assert pounds(minor) == text
