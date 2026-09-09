import uuid

import pytest
from ledgerly_common.audit.models import AuditEntry
from payments.models import Payment

pytestmark = pytest.mark.django_db
WHY = {"reason": "Customer sent it to the wrong person"}


@pytest.fixture
def act(api_as):
    admin = api_as(uuid.uuid4(), role="admin", mfa=True)

    def _act(verb):
        return admin.post(f"/v1/admin/payments/{Payment.objects.get().id}/{verb}", WHY)

    return _act


def test_reversing_gives_the_money_back(act, send, core, mine, bob):
    send()
    body = act("reverse").json()
    assert body["status"] == "reversed"
    assert body["events"][-1]["reason"] == WHY["reason"]
    assert (core.balances[mine["id"]], core.balances[bob["id"]]) == (10_000, 0)
    assert act("reverse").status_code == 409
    assert AuditEntry.objects.count() == 1


def test_money_that_was_spent_can_not_be_reversed(act, send, core, bob):
    send()
    core.balances[bob["id"]] = 0
    assert act("reverse").json()["error"]["code"] == "insufficient_funds"
    assert Payment.objects.get().status == "posted"
    assert not AuditEntry.objects.exists()


@pytest.mark.parametrize(("verb", "status"), [("approve", "posted"), ("reject", "rejected")])
def test_deciding_a_held_payment(act, api_as, send, core, mine, verb, status):
    core.balances[mine["id"]] = 10_000_00
    send(amount=5_000_00)
    admin = api_as(uuid.uuid4(), role="admin", mfa=True)
    queue = admin.get("/v1/admin/payments?status=in_review").json()["results"]
    assert queue[0]["events"][-1]["reason"] == "large_amount"
    assert act(verb).json()["status"] == status
    assert admin.get("/v1/admin/payments?status=in_review").json()["results"] == []


def test_customers_can_not_reverse(api_as, send, mine):
    payment_id = send().json()["id"]
    url = f"/v1/admin/payments/{payment_id}/reverse"
    assert api_as(mine["customer_id"]).post(url, WHY).status_code == 403
