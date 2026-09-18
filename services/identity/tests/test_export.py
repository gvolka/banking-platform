import pytest
from ledgerly_common.http import ServiceClient, Unavailable

from tests.test_kyc import submit

pytestmark = pytest.mark.django_db


def test_the_export_joins_every_service(api, login, alice, monkeypatch):
    token, asked = login(alice)["access"], []
    submit(api)

    def fake_get(client, path, headers):
        asked.append((client.name, headers["Authorization"]))
        return {client.name: "their part"}

    monkeypatch.setattr(ServiceClient, "get", fake_get)
    body = api.get("/v1/me/export").json()
    assert body["login"]["email"] == alice.email
    assert body["identity_check"]["full_name"] == "Alice Smith"
    assert (body["core"], body["payments"]) == ("their part", "their part")
    # Asked as the customer, not as an all-seeing service
    assert asked == [("core", f"Bearer {token}"), ("payments", f"Bearer {token}")]


def test_no_half_exports(api, login, alice, monkeypatch):
    login(alice)

    def down(*args, **kwargs):
        raise Unavailable

    monkeypatch.setattr(ServiceClient, "get", down)
    assert api.get("/v1/me/export").status_code == 503
