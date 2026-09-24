"""Moves events from the outbox table to Kafka.

It marks an event as published only after Kafka has confirmed it. A crash in between means
the event goes out twice, never zero times, so whoever reads them has to ignore repeats.
"""

import json
from datetime import timedelta

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from ledgerly_common.outbox.models import OutboxEvent

BATCH = 200
KEEP_FOR = timedelta(days=7)


def make_producer():
    from confluent_kafka import Producer

    return Producer(
        {
            "bootstrap.servers": settings.KAFKA_SERVERS,
            "security.protocol": settings.KAFKA_SECURITY_PROTOCOL,
            "acks": "all",
            "enable.idempotence": True,
            "delivery.timeout.ms": 10_000,
        }
    )


@transaction.atomic
def publish_batch(producer):
    """Publish the oldest waiting events. Returns how many Kafka confirmed."""
    if not _only_relay_running():
        return 0
    events = list(OutboxEvent.objects.filter(published_at=None).order_by("id")[:BATCH])
    confirmed = []
    for event in events:

        def on_delivery(error, message, event=event):
            if error is None:
                confirmed.append(event.id)

        producer.produce(
            settings.EVENTS_TOPIC,
            key=event.aggregate_id,
            value=json.dumps(
                {
                    "event_id": str(event.event_id),
                    "type": event.type,
                    "aggregate_id": event.aggregate_id,
                    "occurred_at": event.created_at.isoformat(),
                    "payload": event.payload,
                }
            ),
            headers={"traceparent": event.traceparent},
            on_delivery=on_delivery,
        )
    producer.flush()
    OutboxEvent.objects.filter(id__in=confirmed).update(published_at=timezone.now())
    return len(confirmed)


def purge():
    """Published events have done their job. Kafka and the tables they describe remain."""
    old = OutboxEvent.objects.filter(published_at__lt=timezone.now() - KEEP_FOR)
    return old.delete()[0]


def _only_relay_running():
    """With two relays at once, events about the same payment could overtake each other."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_xact_lock(hashtext('outbox-relay'))")
        return cursor.fetchone()[0]
