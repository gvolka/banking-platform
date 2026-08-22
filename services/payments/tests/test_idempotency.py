import threading
import uuid
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.db import connection
from django.utils import timezone
from payments.models import IdempotencyKey, Payment
from payments.services import engine, idempotency

pytestmark = pytest.mark.django_db
KEY = uuid.uuid4()


@pytest.mark.parametrize("redis_lost", [False, True])
def test_a_retry_gets_the_first_answer_and_pays_once(send, core, mine, redis_lost):
    first = send(key=KEY)
    if redis_lost:
        cache.clear()
    again = send(key=KEY)
    assert (again.status_code, again.json()) == (201, first.json())
    assert again.headers["Idempotent-Replayed"] == "true"
    assert Payment.objects.count() == 1
    assert core.balances[mine["id"]] == 7_500


def test_a_failure_is_repeated_too(send, core, mine):
    first = send(key=KEY, amount=99_999)
    core.balances[mine["id"]] = 1_000_000  # the money arrives later
    assert send(key=KEY, amount=99_999).json() == first.json()


def test_the_same_key_for_something_else_is_refused(send):
    send(key=KEY)
    response = send(key=KEY, amount=2_501)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "idempotency_key_reused"


def test_keys_belong_to_one_customer(send):
    send(key=KEY)
    # A stranger with the same key learns nothing about Alice's payment
    assert send(key=KEY, who=uuid.uuid4()).status_code == 404


def test_the_key_is_required(api_as, mine):
    body = {"source_account_id": mine["id"], "payee_id": mine["id"], "amount_minor": 1}
    response = api_as(mine["customer_id"]).post("/v1/transfers", body)
    assert response.json()["error"]["code"] == "idempotency_key_missing"


@pytest.mark.parametrize("lost", ["hold:before", "hold:after", "post:before", "post:after"])
def test_a_retry_finishes_what_a_crash_interrupted(send, core, mine, bob, lost):
    """Whatever we lost contact at, the money must end up moving exactly once."""
    core.breaks = [lost]
    assert send(key=KEY).status_code == 202
    assert send(key=KEY).status_code == 201
    assert (core.balances[mine["id"]], core.balances[bob["id"]]) == (7_500, 2_500)
    assert (len(core.holds), len(core.journals)) == (1, 1)


def test_a_twin_request_is_told_to_wait(send, monkeypatch):
    monkeypatch.setattr(engine, "_take_lease", lambda payment: False)
    assert send(key=KEY).json()["error"]["code"] == "still_working"


def test_a_key_can_be_used_again_after_a_day(send, core):
    send(key=KEY)
    cache.clear()
    IdempotencyKey.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    send(key=KEY)
    assert len(core.journals) == 2
    IdempotencyKey.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert idempotency.purge() == 1


@pytest.mark.django_db(transaction=True)
def test_ten_racing_twins_pay_once(send, core, mine):
    codes, barrier = [], threading.Barrier(10)

    def run():
        barrier.wait()
        codes.append(send(key=KEY).status_code)
        connection.close()

    threads = [threading.Thread(target=run) for _ in range(10)]
    [thread.start() for thread in threads]
    [thread.join() for thread in threads]
    assert set(codes) <= {201, 409}
    assert 201 in codes
    assert Payment.objects.count() == 1
    assert core.balances[mine["id"]] == 7_500
