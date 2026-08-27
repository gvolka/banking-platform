import time
import uuid

import pytest
from ledgerly_common.testing import (  # noqa: F401
    api,
    api_as,
    django_db_modify_db_settings,
    django_db_setup,
    fresh_cache,
    service_api,
)
from tests.helpers import ALICE


@pytest.fixture
def core(monkeypatch):
    from payments import clients
    from tests.fakes import FakeCore

    fake = FakeCore()
    monkeypatch.setattr(clients, "core", fake)
    return fake


@pytest.fixture
def identity(monkeypatch):
    from payments import clients
    from tests.fakes import FakeIdentity

    fake = FakeIdentity()
    monkeypatch.setattr(clients, "identity", fake)
    return fake


@pytest.fixture
def mine(core):
    return core.open(ALICE, balance=10_000)


@pytest.fixture
def bob(core):
    return core.open()


@pytest.fixture
def payee(db, bob):
    from payments.models import Payee

    return Payee.objects.create(
        customer_id=ALICE,
        name="Bob Jones",
        sort_code=bob["sort_code"],
        account_number=bob["account_number"],
        account_id=bob["id"],
        currency=bob["currency"],
        name_check="match",
    )


@pytest.fixture
def send(api_as, mine, payee):
    def _send(amount=2_500, who=ALICE, key=None, mfa_at="now", **changes):
        body = {
            "source_account_id": mine["id"],
            "payee_id": str(payee.id),
            "amount_minor": amount,
            "reference": "Dinner",
        } | changes
        body = {key: value for key, value in body.items() if value is not None}
        mfa_at = time.time() if mfa_at == "now" else mfa_at
        return api_as(who, mfa_at=mfa_at).post(
            "/v1/transfers", body, HTTP_IDEMPOTENCY_KEY=str(key or uuid.uuid4())
        )

    return _send
