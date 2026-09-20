import logging

from django.db import IntegrityError, transaction
from ledgerly_common.http import Refused, Unavailable

from payments import clients
from payments.errors import KeyReused, TryAgainLater
from payments.models import TopUp
from payments.services import cards
from payments.services.transfers import own_account

log = logging.getLogger(__name__)


def start(*, customer_id, key, account_id, amount_minor, card):
    """Ask the provider to take the money. Whether it worked arrives later, by webhook."""
    topup = TopUp.objects.filter(customer_id=customer_id, idempotency_key=key).first()
    if topup is None:
        account = own_account(customer_id, account_id)
        try:
            with transaction.atomic():
                topup = TopUp.objects.create(
                    customer_id=customer_id,
                    idempotency_key=key,
                    account_id=account["id"],
                    amount_minor=amount_minor,
                    currency=account["currency"],
                )
        except IntegrityError:
            topup = TopUp.objects.get(customer_id=customer_id, idempotency_key=key)
    if (str(topup.account_id), topup.amount_minor) != (str(account_id), amount_minor):
        raise KeyReused()
    if not topup.provider_reference:
        # Safe to repeat after a crash: the provider knows this top-up by its id
        reference = cards.provider().charge(topup, card)
        TopUp.objects.filter(id=topup.id).update(provider_reference=reference)
        topup.refresh_from_db()
    return topup


def handle_webhook(event):
    if event["type"] not in ("payment_intent.succeeded", "payment_intent.payment_failed"):
        return
    intent = event["data"]["object"]
    topup_id = (intent["metadata"] or {}).get("topup_id")
    topup = TopUp.objects.filter(id=topup_id).first() if topup_id else None
    if topup is None:
        log.warning("webhook %s is about a payment we don't know", event["id"])
        return
    if event["type"] == "payment_intent.payment_failed":
        TopUp.objects.filter(id=topup.id, status=TopUp.Status.PENDING).update(
            status=TopUp.Status.FAILED, provider_reference=intent["id"]
        )
        return
    received = (intent["amount_received"], intent["currency"].upper())
    if received != (topup.amount_minor, topup.currency):
        log.error("top-up %s expected another amount than %s", topup.id, received)
        return
    settle(topup, intent["id"])


def settle(topup, reference):
    """Put the money in the account. Webhooks repeat themselves, so this has to be repeatable."""
    if topup.status == TopUp.Status.SUCCEEDED:
        return
    try:
        clearing = clients.core.system_account("card_clearing", topup.currency)
        journal = clients.core.post_journal(
            idem_key=f"topup:{topup.id}",
            type="topup",
            lines=[
                {
                    "account_id": clearing["id"],
                    "amount_minor": -topup.amount_minor,
                    "description": f"Card top-up {reference}"[:140],
                },
                {
                    "account_id": str(topup.account_id),
                    "amount_minor": topup.amount_minor,
                    "description": "Card top-up",
                },
            ],
        )
    except (Refused, Unavailable):
        # Anything but a 2xx makes the provider send the webhook again later
        raise TryAgainLater() from None
    TopUp.objects.filter(id=topup.id).update(
        status=TopUp.Status.SUCCEEDED, journal_id=journal["id"], provider_reference=reference
    )
