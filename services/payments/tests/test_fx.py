import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from hypothesis import given
from hypothesis import strategies as st
from payments.models import FxQuote, Payment
from payments.services.fx import PER_POUND, price

from tests.helpers import ALICE

pytestmark = pytest.mark.django_db
currency = st.sampled_from(sorted(PER_POUND))


@pytest.fixture
def euros(core):
    return core.open(ALICE, currency="EUR")


@pytest.fixture
def get_quote(api_as, mine, euros):
    def _quote(sell_minor=10_000, who=ALICE, **changes):
        body = {
            "sell_account_id": mine["id"],
            "buy_account_id": euros["id"],
            "sell_minor": sell_minor,
        } | changes
        return api_as(who).post("/v1/fx/quotes", body)

    return _quote


@pytest.fixture
def exchange(api_as):
    def _exchange(quote_id, key=None, who=ALICE):
        key = str(key or uuid.uuid4())
        body = {"quote_id": quote_id}
        return api_as(who).post("/v1/fx/exchanges", body, HTTP_IDEMPOTENCY_KEY=key)

    return _exchange


def test_exchange_at_the_quoted_price(get_quote, exchange, core, mine, euros):
    quote = get_quote().json()
    # 1.165 less half a percent, rounded down
    assert (quote["rate"], quote["buy_minor"]) == ("1.159175", 11_591)
    assert exchange(quote["id"]).status_code == 201
    assert (core.balances[mine["id"]], core.balances[euros["id"]]) == (0, 11_591)
    revenue = core.system_account("fx_revenue", "EUR")
    assert revenue["ledger_balance"] == 11_650 - 11_591


def test_a_quote_works_once(get_quote, exchange, core, mine):
    core.balances[mine["id"]] = 50_000
    quote_id, key = get_quote().json()["id"], uuid.uuid4()
    assert exchange(quote_id, key).json() == exchange(quote_id, key).json()
    assert exchange(quote_id).json()["error"]["code"] == "quote_used"
    assert Payment.objects.count() == 1


def test_a_quote_expires_and_is_personal(get_quote, exchange):
    quote_id = get_quote().json()["id"]
    assert exchange(quote_id, who=uuid.uuid4()).status_code == 409
    FxQuote.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert exchange(quote_id).json()["error"]["code"] == "quote_expired"


def test_not_enough_money(get_quote, exchange):
    response = exchange(get_quote(sell_minor=10_001).json()["id"])
    assert response.json()["error"]["code"] == "insufficient_funds"


def test_bad_quotes(get_quote, core, mine):
    pounds = core.open(ALICE)
    assert get_quote(buy_account_id=pounds["id"]).status_code == 422
    assert get_quote(sell_minor=0).status_code == 400
    assert get_quote(who=uuid.uuid4()).status_code == 404


@given(st.integers(1, 10**10), currency, currency)
def test_rounding_never_favours_the_customer(sell_minor, sell, buy):
    rate, bought, revenue = price(sell_minor, sell, buy)
    assert bought <= sell_minor * rate
    assert revenue >= 0
    worth = sell_minor * PER_POUND[buy] / PER_POUND[sell]
    assert abs(bought + revenue - worth) <= Decimal("0.5")
