import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import CommandError, call_command
from django.utils import timezone
from payments.management.commands.fake_stripe import signed_event
from payments.models import FakeCharge, TopUp
from payments.services import cards

from tests.helpers import ALICE

pytestmark = pytest.mark.django_db
KEY = uuid.uuid4()


@pytest.fixture
def top_up(api_as, mine):
    def _top_up(amount=5_000, key=None, who=ALICE, **changes):
        body = {"account_id": mine["id"], "amount_minor": amount} | changes
        return api_as(who).post("/v1/topups", body, HTTP_IDEMPOTENCY_KEY=str(key or uuid.uuid4()))

    return _top_up


@pytest.fixture
def webhook(api):
    def _webhook(charge=None, body=None, signature=None):
        good_body, good_signature = signed_event(charge or FakeCharge.objects.get())
        return api.post(
            "/v1/webhooks/stripe",
            data=body or good_body,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=signature or good_signature,
        )

    return _webhook


def test_the_money_arrives_with_the_webhook_and_only_once(top_up, webhook, core, mine):
    response = top_up()
    assert (response.status_code, response.json()["status"]) == (202, "pending")
    assert core.balances[mine["id"]] == 10_000

    assert [webhook().status_code for _ in range(3)] == [200, 200, 200]
    assert core.balances[mine["id"]] == 15_000
    assert TopUp.objects.get().status == "succeeded"


def test_a_declined_card(top_up, webhook, core, mine):
    top_up(card="declined")
    webhook()
    assert TopUp.objects.get().status == "failed"
    assert core.balances[mine["id"]] == 10_000


def test_a_forged_webhook_is_refused(top_up, webhook, core, mine):
    top_up()
    body, signature = signed_event(FakeCharge.objects.get())
    assert webhook(body=body.replace("5000", "9999999"), signature=signature).status_code == 400
    assert webhook(signature="t=1,v1=nonsense").status_code == 400
    assert core.balances[mine["id"]] == 10_000


def test_a_different_amount_is_not_credited(top_up, webhook, core, mine):
    top_up()
    charge = FakeCharge.objects.get()
    charge.amount_minor = 1
    assert webhook(charge).status_code == 200
    assert core.balances[mine["id"]] == 10_000


@pytest.mark.parametrize("lost", ["post:before", "post:after"])
def test_the_provider_is_asked_to_try_again_when_core_is_down(top_up, webhook, core, mine, lost):
    top_up()
    core.breaks = [lost]
    assert webhook().status_code == 503
    assert webhook().status_code == 200
    assert core.balances[mine["id"]] == 15_000


def test_the_same_key_charges_once(top_up):
    assert top_up(key=KEY).json()["id"] == top_up(key=KEY).json()["id"]
    assert FakeCharge.objects.count() == 1
    assert top_up(key=KEY, amount=6_000).status_code == 422


def test_only_your_own_account(top_up):
    assert top_up(who=uuid.uuid4()).status_code == 404


def test_a_live_stripe_key_is_refused(settings):
    settings.STRIPE_SECRET_KEY = "sk_live_123"
    with pytest.raises(ImproperlyConfigured):
        cards.provider()


def test_reconciliation(top_up, webhook, core, capsys):
    top_up()
    webhook()
    call_command("reconcile_topups")
    assert "top-ups match" in capsys.readouterr().out

    # Paid, but the webhook got lost
    top_up()
    TopUp.objects.filter(status="pending").update(created_at=timezone.now() - timedelta(hours=1))
    with pytest.raises(CommandError, match="never reached the customer"):
        call_command("reconcile_topups")

    # Credited out of thin air
    FakeCharge.objects.all().delete()
    with pytest.raises(CommandError, match="provider never got paid"):
        call_command("reconcile_topups")
