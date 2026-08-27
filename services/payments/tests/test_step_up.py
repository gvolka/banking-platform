import time
import uuid

import pytest

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def rich(core, mine):
    core.balances[mine["id"]] = 10_000_00


@pytest.mark.parametrize("mfa_at", [None, time.time() - 3600])
def test_a_large_payment_needs_a_fresh_code(send, mfa_at):
    response = send(amount=500_00, mfa_at=mfa_at)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "step_up_needed"
    assert send(amount=499_99, mfa_at=mfa_at).status_code == 201


def test_the_same_key_works_after_typing_the_code(send):
    key = uuid.uuid4()
    assert send(amount=500_00, mfa_at=None, key=key).status_code == 403
    assert send(amount=500_00, key=key).status_code == 201
    # Asking again how it went needs no new code
    assert send(amount=500_00, mfa_at=None, key=key).status_code == 201


def test_your_own_accounts_need_no_code(send, core, mine):
    savings = core.open(mine["customer_id"])
    response = send(amount=900_00, mfa_at=None, payee_id=None, destination_account_id=savings["id"])
    assert response.status_code == 201
