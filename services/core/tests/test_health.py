import pytest


def test_live_needs_no_database(client):
    assert client.get("/health/live").json() == {"status": "ok"}


@pytest.mark.django_db
def test_ready_checks_the_database(client):
    assert client.get("/health/ready").status_code == 200
