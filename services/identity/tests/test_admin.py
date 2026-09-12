import uuid

import pytest
from kyc.models import CustomerProfile
from ledgerly_common.audit.models import AuditEntry
from ledgerly_common.testing import access_token
from rest_framework.test import APIClient

from tests.test_kyc import submit

pytestmark = pytest.mark.django_db
WHY = {"reason": "Checked the passport by hand"}


@pytest.fixture
def admin():
    client = APIClient()
    token = access_token(uuid.uuid4(), role="admin", mfa=True)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.mark.parametrize(("verb", "status"), [("approve", "approved"), ("reject", "rejected")])
def test_settle_a_manual_review(api, login, alice, admin, verb, status):
    login(alice)
    submit(api, "Al Review")
    url = f"/v1/admin/customers/{alice.id}/{verb}"
    assert admin.post(url, WHY).json()["kyc_status"] == status
    assert admin.post(url, WHY).status_code == 409
    assert AuditEntry.objects.get().action == f"customer.{status}"
    assert CustomerProfile.objects.get().kyc_status == status


def test_the_list_hides_personal_details_and_opening_them_is_logged(api, login, alice, admin):
    login(alice)
    submit(api)
    listed = admin.get("/v1/admin/customers?kyc_status=approved").json()["results"]
    assert listed[0]["email"] == alice.email
    assert "full_name" not in listed[0]
    assert not AuditEntry.objects.exists()

    detail = admin.get(f"/v1/admin/customers/{alice.id}").json()
    assert detail["full_name"] == "Alice Smith"
    assert detail["checks"][0]["outcome"] == "approved"
    assert AuditEntry.objects.get().action == "customer.viewed"


def test_someone_who_never_did_kyc_can_be_opened(alice, admin):
    detail = admin.get(f"/v1/admin/customers/{alice.id}").json()
    assert (detail["kyc_status"], detail["checks"]) == ("not_started", None)
