import pytest
import requests
from ledgerly_common.http import Refused, ServiceClient, Unavailable


class FakeSession:
    """Answers with each of the given results in turn."""

    def __init__(self, *results):
        self.results = list(results)
        self.calls = []

    def request(self, method, url, **options):
        self.calls.append((method, url, options))
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        status, body = result
        response = requests.Response()
        response.status_code = status
        response._content = body
        return response


@pytest.fixture
def client_with():
    def _client(*results):
        client = ServiceClient("core", "http://core", first_wait=0)
        client.session = FakeSession(*results)
        return client

    return _client


def test_it_retries_timeouts_and_server_errors(client_with):
    client = client_with(requests.ConnectTimeout(), (503, b""), (200, b'{"ok": true}'))
    assert client.post("/x", {"idem_key": "k"}) == {"ok": True}
    bodies = [options["json"] for _, _, options in client.session.calls]
    assert bodies == [{"idem_key": "k"}] * 3


def test_it_gives_up_without_guessing_the_outcome(client_with):
    client = client_with(*[requests.ReadTimeout()] * 3)
    with pytest.raises(Unavailable):
        client.post("/x")


def test_a_refusal_is_final_and_keeps_its_code(client_with):
    body = b'{"error": {"code": "insufficient_funds", "message": "No.", "details": {}}}'
    client = client_with((409, body))
    with pytest.raises(Refused) as refused:
        client.post("/x")
    assert (refused.value.status_code, refused.value.code) == (409, "insufficient_funds")
    assert len(client.session.calls) == 1
