"""The card provider: Stripe in test mode, or a stand-in when there is no Stripe key.

Either way the answer to "did the money arrive?" only ever comes from a signed webhook.
"""

import json
import uuid
from dataclasses import dataclass

import stripe
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from payments.errors import BadSignature, TryAgainLater
from payments.models import FakeCharge

# Stripe's own names for its test cards. No card number is ever typed in or stored.
TEST_CARDS = {"works": "pm_card_visa", "declined": "pm_card_visa_chargeDeclined"}


@dataclass(frozen=True)
class Charge:
    reference: str
    topup_id: str
    amount_minor: int
    currency: str


class StripeTestMode:
    def __init__(self, key):
        if not key.startswith(("sk_test_", "rk_test_")):
            raise ImproperlyConfigured("Ledgerly only ever runs with a Stripe test key")
        self.client = stripe.StripeClient(key, max_network_retries=2)

    def charge(self, topup, card):
        try:
            intent = self.client.v1.payment_intents.create(
                {
                    "amount": topup.amount_minor,
                    "currency": topup.currency.lower(),
                    "payment_method": TEST_CARDS[card],
                    "payment_method_types": ["card"],
                    "confirm": True,
                    "metadata": {"topup_id": str(topup.id)},
                },
                {"idempotency_key": str(topup.id)},
            )
        except stripe.CardError as error:
            return error.error.payment_intent.id  # the webhook will say it failed
        except stripe.StripeError:
            raise TryAgainLater() from None
        return intent.id

    def succeeded_since(self, when):
        intents = self.client.v1.payment_intents.list(
            {"created": {"gte": int(when.timestamp())}, "limit": 100}
        )
        for intent in intents.auto_paging_iter():
            if intent.status == "succeeded" and "topup_id" in intent.metadata:
                yield Charge(
                    intent.id,
                    intent.metadata["topup_id"],
                    intent.amount_received,
                    intent.currency.upper(),
                )


class FakeStripe:
    """Behaves the same from our side. `manage.py fake_stripe` sends its webhooks."""

    def charge(self, topup, card):
        charge, _ = FakeCharge.objects.get_or_create(
            topup_id=topup.id,
            defaults={
                "reference": f"pi_fake_{uuid.uuid4().hex}",
                "amount_minor": topup.amount_minor,
                "currency": topup.currency,
                "succeeded": card == "works",
            },
        )
        return charge.reference

    def succeeded_since(self, when):
        for charge in FakeCharge.objects.filter(succeeded=True, created_at__gte=when):
            yield Charge(
                charge.reference, str(charge.topup_id), charge.amount_minor, charge.currency
            )


def provider():
    key = settings.STRIPE_SECRET_KEY
    return StripeTestMode(key) if key else FakeStripe()


def read_webhook(body, signature):
    """Check that a webhook really comes from the provider, and is recent, before reading it."""
    try:
        stripe.Webhook.construct_event(body, signature, settings.STRIPE_WEBHOOK_SECRET)
    except (ValueError, stripe.SignatureVerificationError):
        raise BadSignature() from None
    return json.loads(body)
