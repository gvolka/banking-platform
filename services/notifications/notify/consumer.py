"""Reads events from Kafka, one at a time and in order.

The offset is committed after an event is dealt with, so a crash means reading it again, and
ProcessedEvent makes reading it again harmless. An event that keeps failing goes to a
dead-letter topic for a person to look at, so it can't block the ones behind it.
"""

import json
import logging
import time

from django.conf import settings
from django.db import OperationalError
from ledgerly_common.tracing import continue_from, tracer

from notify.services import handle

log = logging.getLogger(__name__)
ATTEMPTS = 5


def make_consumer():
    from confluent_kafka import Consumer

    consumer = Consumer(
        {
            "bootstrap.servers": settings.KAFKA_SERVERS,
            "security.protocol": settings.KAFKA_SECURITY_PROTOCOL,
            "group.id": "notifications",
            "enable.auto.commit": False,
            "auto.offset.reset": "earliest",
        }
    )
    consumer.subscribe([settings.EVENTS_TOPIC])
    return consumer


def process(message, dead_letters, *, first_wait=0.2):
    """Handle one Kafka message, whatever it takes. Never raises because of its contents."""
    headers = {name: value.decode() for name, value in message.headers() or []}
    context = continue_from(headers.get("traceparent"))
    with tracer.start_as_current_span("handle event", context=context):
        _process(message, dead_letters, first_wait)


def _process(message, dead_letters, first_wait):
    for attempt in range(ATTEMPTS):
        if attempt:
            time.sleep(first_wait * 2**attempt)
        try:
            handle(json.loads(message.value()))
            return
        except OperationalError:
            # Our database is down, which isn't the event's fault. Stop, and let a restart
            # read it again.
            raise
        except Exception as problem:
            log.warning("event failed, attempt %s: %r", attempt + 1, problem)
            error = problem
    log.error("event sent to dead letters: %r", error)
    dead_letters.produce(
        settings.DEAD_LETTER_TOPIC,
        key=message.key(),
        value=message.value(),
        headers={"error": repr(error)[:500]},
    )
    if dead_letters.flush(10):
        raise RuntimeError("could not save a dead letter")
