import json
import logging

import pytest
from ledger.services.reconciliation import reconcile
from ledgerly_common.logs import JsonFormatter, mask

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("sent to alice.smith@example.com", "sent to a***@example.com"),
        ("To 12345678 · Rent", "To ****5678 · Rent"),
        ("card 4242424242424242", "card ****4242"),
        ("Bearer eyJhbGci.eyJzdWIi.c2ln", "Bearer [token]"),
        ("took 1234 ms in 2026", "took 1234 ms in 2026"),
        # An id is not a person's detail, and we need it to find things
        ("id 1b4e28ba-2fa1-11d2-883f-12345678abcd", "id 1b4e28ba-2fa1-11d2-883f-12345678abcd"),
    ],
)
def test_personal_details_are_masked(text, masked):
    assert mask(text) == masked


def test_log_lines_are_json():
    record = logging.LogRecord("x", logging.INFO, "", 1, "hello %s", ("bob@b.com",), None)
    assert json.loads(JsonFormatter().format(record))["message"] == "hello b***@b.com"


def test_the_request_log_says_who_but_not_what_they_searched(service_api, caplog):
    with caplog.at_level(logging.INFO, "ledgerly.request"):
        service_api.get("/internal/accounts/00000000-0000-0000-0000-000000000000?q=secret")
    fields = caplog.records[-1].extra_fields
    assert (fields["status"], fields["user_id"]) == (404, "core")
    assert "secret" not in json.dumps(fields)


def test_metrics(client, service_api):
    service_api.get("/internal/accounts/00000000-0000-0000-0000-000000000000")
    reconcile()
    text = client.get("/metrics").content.decode()
    assert 'route="internal/accounts/<uuid:pk>"' in text
    assert 'ledgerly_books_balance{service="core"} 1.0' in text
    assert "ledgerly_outbox_waiting" in text
