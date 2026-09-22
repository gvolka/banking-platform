import json

import pytest
from django.db import transaction
from ledgerly_common.outbox.events import emit
from ledgerly_common.outbox.models import OutboxEvent
from ledgerly_common.outbox.relay import publish_batch

pytestmark = pytest.mark.django_db


class FakeProducer:
    def __init__(self, broken=False):
        self.broken = broken
        self.sent = []

    def produce(self, topic, key, value, headers, on_delivery):
        self.sent.append(json.loads(value))
        on_delivery("broker down" if self.broken else None, None)

    def flush(self):
        pass


def test_a_payment_and_its_event_are_saved_together(send):
    send()
    event = OutboxEvent.objects.get()
    assert event.type == "PaymentPosted"
    assert event.payload["amount_minor"] == 2_500


def test_no_event_without_the_change():
    with pytest.raises(ZeroDivisionError), transaction.atomic():
        emit("PaymentPosted", "p1")
        raise ZeroDivisionError
    assert not OutboxEvent.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_emit_insists_on_a_transaction():
    with pytest.raises(RuntimeError):
        emit("PaymentPosted", "p1")


def test_events_go_out_in_order_and_only_once():
    for number in range(3):
        emit("PaymentPosted", number)
    producer = FakeProducer()
    assert publish_batch(producer) == 3
    assert publish_batch(producer) == 0
    assert [event["aggregate_id"] for event in producer.sent] == ["0", "1", "2"]


def test_an_unconfirmed_event_is_tried_again():
    emit("PaymentPosted", "p1")
    assert publish_batch(FakeProducer(broken=True)) == 0
    assert publish_batch(FakeProducer()) == 1
