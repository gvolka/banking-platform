from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from payments.models import Payment

pytestmark = pytest.mark.django_db


def go_quiet(**changes):
    Payment.objects.update(updated_at=timezone.now() - timedelta(minutes=1), **changes)


@pytest.mark.parametrize("lost", ["hold:before", "hold:after", "post:before", "post:after"])
def test_interrupted_payments_get_finished(send, core, mine, bob, lost):
    core.breaks = [lost]
    send()
    go_quiet()
    call_command("resume_payments")
    call_command("resume_payments")
    assert Payment.objects.get().status == "posted"
    assert (core.balances[mine["id"]], core.balances[bob["id"]]) == (7_500, 2_500)


def test_a_payment_someone_is_working_on_is_left_alone(send, core):
    core.breaks = ["hold:before"]
    send()
    go_quiet(leased_until=timezone.now() + timedelta(seconds=30))
    call_command("resume_payments")
    assert Payment.objects.get().status == "risk_check"


def test_a_worker_that_died_loses_its_lease(send, core):
    core.breaks = ["hold:before"]
    send()
    go_quiet(leased_until=timezone.now() - timedelta(seconds=1))
    call_command("resume_payments")
    assert Payment.objects.get().status == "posted"
