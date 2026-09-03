import uuid

import pytest
from django.db import IntegrityError, transaction
from ledger.errors import AccountNotActive
from ledger.services.accounts import system_account
from ledgerly_common.audit.models import AuditEntry

from tests.helpers import customer_account, move

pytestmark = pytest.mark.django_db
ADMIN = uuid.uuid4()
WHY = {"reason": "Customer reported a lost phone"}


@pytest.fixture
def admin(api_as):
    return api_as(ADMIN, role="admin", mfa=True)


def test_freeze_stops_money_leaving_and_is_written_down(admin):
    alice, bank = customer_account(), system_account("suspense", "GBP")
    move(bank, alice, 100)
    response = admin.post(f"/v1/admin/accounts/{alice.id}/freeze", WHY)
    assert response.json()["status"] == "frozen"
    with pytest.raises(AccountNotActive):
        move(alice, bank, 1)

    entry = admin.get("/v1/admin/audit").json()["results"][0]
    assert (entry["actor_id"], entry["action"]) == (str(ADMIN), "account.frozen")
    assert (entry["target_id"], entry["reason"]) == (str(alice.id), WHY["reason"])

    admin.post(f"/v1/admin/accounts/{alice.id}/unfreeze", WHY)
    move(alice, bank, 1)


def test_a_reason_is_compulsory(admin):
    alice = customer_account()
    assert admin.post(f"/v1/admin/accounts/{alice.id}/freeze", {}).status_code == 400
    alice.refresh_from_db()
    assert alice.status == "active"


def test_a_refused_action_leaves_no_entry(admin):
    alice = customer_account()
    assert admin.post(f"/v1/admin/accounts/{alice.id}/unfreeze", WHY).status_code == 409
    assert not AuditEntry.objects.exists()


@pytest.mark.parametrize("claims", [{}, {"role": "admin", "mfa": False}])
def test_only_admins_who_used_mfa(api_as, claims):
    client = api_as(ADMIN, **claims)
    alice = customer_account()
    assert client.post(f"/v1/admin/accounts/{alice.id}/freeze", WHY).status_code == 403
    assert client.get("/v1/admin/audit").status_code == 403


def test_a_customers_accounts(admin):
    alice = customer_account()
    customer_account()
    listed = admin.get(f"/v1/admin/accounts?customer_id={alice.customer_id}").json()
    assert [account["id"] for account in listed] == [str(alice.id)]
    assert admin.get("/v1/admin/accounts").status_code == 400


def test_the_audit_log_can_not_be_edited(admin):
    admin.post(f"/v1/admin/accounts/{customer_account().id}/freeze", WHY)
    with pytest.raises(IntegrityError, match="append-only"), transaction.atomic():
        AuditEntry.objects.all().delete()
