"""Currency exchange: a price that holds for 30 seconds, then the trade at that price.

Rates are Decimal and never float. The customer's amount is rounded down and whatever is left
goes to the bank's revenue account, so every fraction of a penny ends up somewhere on purpose.
"""

from datetime import timedelta
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, Decimal

from django.utils import timezone

from payments import clients
from payments.errors import (
    QuoteExpired,
    QuoteUsed,
    SameCurrency,
    TooSmallToExchange,
)
from payments.models import FxQuote, Payment
from payments.services.transfers import own_account

# A made-up market: how much one pound buys. A real one would be a price feed.
PER_POUND = {"GBP": Decimal("1"), "EUR": Decimal("1.1650"), "USD": Decimal("1.3420")}
SPREAD = Decimal("0.005")
VALID_FOR = timedelta(seconds=30)


def price(sell_minor, sell, buy):
    """Returns (rate for the customer, what they get, what the bank keeps), in buy money."""
    market = PER_POUND[buy] / PER_POUND[sell]
    rate = (market * (1 - SPREAD)).quantize(Decimal("0.000001"), ROUND_DOWN)
    bought = int((sell_minor * rate).to_integral_value(ROUND_DOWN))
    worth = int((sell_minor * market).to_integral_value(ROUND_HALF_EVEN))
    # Rounding down can't give away more than it's worth, but be sure
    return rate, bought, max(0, worth - bought)


def quote(*, customer_id, sell_account_id, buy_account_id, sell_minor):
    sell, buy = own_account(customer_id, sell_account_id), own_account(customer_id, buy_account_id)
    if sell["currency"] == buy["currency"]:
        raise SameCurrency()
    rate, buy_minor, revenue_minor = price(sell_minor, sell["currency"], buy["currency"])
    if buy_minor == 0:
        raise TooSmallToExchange()
    return FxQuote.objects.create(
        customer_id=customer_id,
        sell_account_id=sell["id"],
        sell_currency=sell["currency"],
        sell_minor=sell_minor,
        buy_account_id=buy["id"],
        buy_currency=buy["currency"],
        buy_minor=buy_minor,
        revenue_minor=revenue_minor,
        rate=rate,
        expires_at=timezone.now() + VALID_FOR,
    )


def prepare(*, customer_id, quote_id):
    """Check that the quote can still be used and return the fields for its Payment."""
    found = FxQuote.objects.filter(id=quote_id, customer_id=customer_id).first()
    if found is None or found.expires_at < timezone.now():
        raise QuoteExpired()
    # Two requests at once could both get past this. The one-to-one column stops the second.
    if Payment.objects.filter(quote=found).exists():
        raise QuoteUsed()
    pair = f"{found.sell_currency} to {found.buy_currency} at {found.rate.normalize()}"
    return {
        "kind": Payment.Kind.FX,
        "customer_id": customer_id,
        "source_account_id": found.sell_account_id,
        "destination_account_id": found.buy_account_id,
        "amount_minor": found.sell_minor,
        "currency": found.sell_currency,
        "between_own_accounts": True,
        "source_text": f"Exchanged {pair}",
        "destination_text": f"Exchanged {pair}",
        "quote": found,
    }


def journal_lines(payment):
    """The pounds side and the euros side each sum to zero on their own. The clearing accounts
    show what the bank owes in one currency and is owed in the other."""
    quote = payment.quote
    clearing_in = clients.core.system_account("fx_clearing", quote.sell_currency)
    clearing_out = clients.core.system_account("fx_clearing", quote.buy_currency)
    lines = [
        (payment.source_account_id, -quote.sell_minor, payment.source_text),
        (clearing_in["id"], quote.sell_minor, f"Exchange {payment.id}"),
        (
            clearing_out["id"],
            -(quote.buy_minor + quote.revenue_minor),
            f"Exchange {payment.id}",
        ),
        (payment.destination_account_id, quote.buy_minor, payment.destination_text),
    ]
    if quote.revenue_minor:
        revenue = clients.core.system_account("fx_revenue", quote.buy_currency)
        lines.append((revenue["id"], quote.revenue_minor, f"Spread {payment.id}"))
    return [
        {"account_id": str(account_id), "amount_minor": amount, "description": text}
        for account_id, amount, text in lines
    ]
