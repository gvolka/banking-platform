import hashlib
import hmac
import json
import time

import requests
from django.conf import settings
from django.core.management.base import BaseCommand

from payments.models import FakeCharge


class Command(BaseCommand):
    help = "Stand in for Stripe: deliver a signed webhook for each fake charge until it's accepted"

    def add_arguments(self, parser):
        parser.add_argument("url", help="Where to send the webhooks")
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, url, once=False, **options):
        while True:
            for charge in FakeCharge.objects.filter(webhook_delivered=False)[:50]:
                if self.deliver(charge, url):
                    FakeCharge.objects.filter(pk=charge.pk).update(webhook_delivered=True)
            if once:
                return
            time.sleep(1)

    def deliver(self, charge, url):
        body, signature = signed_event(charge)
        headers = {"Content-Type": "application/json", "Stripe-Signature": signature}
        try:
            return requests.post(url, data=body, headers=headers, timeout=10).ok
        except requests.RequestException:
            return False


def signed_event(charge):
    outcome = "succeeded" if charge.succeeded else "payment_failed"
    body = json.dumps(
        {
            "id": f"evt_fake_{charge.reference[8:]}",
            "object": "event",
            "type": f"payment_intent.{outcome}",
            "data": {
                "object": {
                    "id": charge.reference,
                    "object": "payment_intent",
                    "amount_received": charge.amount_minor if charge.succeeded else 0,
                    "currency": charge.currency.lower(),
                    "metadata": {"topup_id": str(charge.topup_id)},
                }
            },
        }
    )
    now = int(time.time())
    key = settings.STRIPE_WEBHOOK_SECRET.encode()
    signature = hmac.new(key, f"{now}.{body}".encode(), hashlib.sha256).hexdigest()
    return body, f"t={now},v1={signature}"
