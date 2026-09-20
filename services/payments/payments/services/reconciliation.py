"""Compares three stories about card money: the provider's, ours and the ledger's."""

import logging
from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone

from payments import clients
from payments.models import TopUp
from payments.services import cards

log = logging.getLogger(__name__)
# A webhook can take a while, so a very new difference isn't a problem yet
SETTLING = timedelta(minutes=10)


def compare_topups(days=3):
    since, settled_by = timezone.now() - timedelta(days=days), timezone.now() - SETTLING
    theirs = {charge.topup_id: charge for charge in cards.provider().succeeded_since(since)}
    ours = {str(topup.id): topup for topup in TopUp.objects.filter(created_at__gte=since)}
    problems = []

    for topup_id, charge in theirs.items():
        topup = ours.get(topup_id)
        if topup is None:
            problems.append(f"{charge.reference}: paid, but we have no such top-up")
        elif topup.amount_minor != charge.amount_minor:
            problems.append(f"{charge.reference}: paid a different amount than we recorded")
        elif topup.status != TopUp.Status.SUCCEEDED and topup.created_at < settled_by:
            problems.append(f"{charge.reference}: paid, but never reached the customer")
    for topup_id, topup in ours.items():
        if topup.status == TopUp.Status.SUCCEEDED and topup_id not in theirs:
            problems.append(f"top-up {topup_id}: credited, but the provider never got paid")

    credited = TopUp.objects.filter(status=TopUp.Status.SUCCEEDED).order_by()
    for row in credited.values("currency").annotate(total=Sum("amount_minor")):
        clearing = clients.core.system_account("card_clearing", row["currency"])
        if clearing["ledger_balance"] != -row["total"]:
            problems.append(f"{row['currency']}: top-ups don't add up to the clearing account")

    if problems:
        log.error("top-up reconciliation found problems: %s", problems)
    return problems
