"""What to tell the customer about each kind of event."""

SYMBOLS = {"GBP": "£", "EUR": "€", "USD": "$"}
FAILURES = {
    "insufficient_funds": "there wasn't enough money in the account",
    "account_not_active": "one of the accounts can't be used right now",
    "daily_limit_reached": "it would take you over your daily limit",
}


def money(amount_minor, currency):
    pounds, pence = divmod(abs(amount_minor), 100)
    return f"{SYMBOLS[currency]}{pounds:,}.{pence:02d}"


def messages_for(event):
    """Returns a list of (customer_id, subject, body)."""
    make = MAKERS.get(event["type"])
    return make(event) if make else []


def _fixed(subject, body):
    return lambda event: [(event["aggregate_id"], subject, body)]


def _journal_posted(event):
    """Everyone whose balance changed hears about it, whichever service moved the money."""
    messages = []
    for line in event["payload"]["lines"]:
        if line["customer_id"] is None:
            continue  # the bank's own account
        amount = money(line["amount_minor"], line["currency"])
        what = "in to" if line["amount_minor"] > 0 else "out of"
        subject = f"{amount} {what} account ending {line['account_number'][-4:]}"
        messages.append((line["customer_id"], subject, line["description"]))
    return messages


def _payment_failed(event):
    payload = event["payload"]
    amount = money(payload["amount_minor"], payload["currency"])
    why = FAILURES.get(payload["failure_code"], "something went wrong")
    body = f"Your payment of {amount} didn't go through because {why}. No money has moved."
    return [(payload["customer_id"], "Your payment didn't go through", body)]


def _payment_in_review(event):
    payload = event["payload"]
    amount = money(payload["amount_minor"], payload["currency"])
    body = f"We're checking your payment of {amount} before we send it, to keep your money safe."
    return [(payload["customer_id"], "We're checking your payment", body)]


def _payment_rejected(event):
    payload = event["payload"]
    amount = money(payload["amount_minor"], payload["currency"])
    body = f"We looked at your payment of {amount} and decided not to send it. No money has moved."
    return [(payload["customer_id"], "We didn't send your payment", body)]


MAKERS = {
    "UserRegistered": _fixed("Welcome to Ledgerly", "Next, tell us who you are."),
    "UserVerified": _fixed("You're verified", "You can open an account and start using it."),
    "UserInReview": _fixed("We're checking your details", "Someone will look at them soon."),
    "UserRejected": _fixed("We can't open an account for you", "We couldn't verify your details."),
    "PasswordChanged": _fixed(
        "Your password was changed", "If this wasn't you, reset it now and contact us."
    ),
    "JournalPosted": _journal_posted,
    "PaymentFailed": _payment_failed,
    "PaymentInReview": _payment_in_review,
    "PaymentRejected": _payment_rejected,
}
