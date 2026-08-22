import pytest
from ledgerly_common.testing import (  # noqa: F401
    api,
    api_as,
    django_db_modify_db_settings,
    django_db_setup,
    fresh_cache,
    service_api,
)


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
