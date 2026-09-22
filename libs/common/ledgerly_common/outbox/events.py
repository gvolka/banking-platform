import json

from django.db import connection
from rest_framework.utils.encoders import JSONEncoder

from ledgerly_common.outbox.models import OutboxEvent
from ledgerly_common.tracing import current_traceparent


def emit(type, aggregate_id, /, **payload):
    """Save an event in the current transaction.

    Writing to the database and to Kafka separately would sometimes do one and not the other.
    This way the event exists if, and only if, the change it describes was committed.
    """
    if not connection.in_atomic_block:
        raise RuntimeError("emit() has to be in the same transaction as the change")
    payload = json.loads(json.dumps(payload, cls=JSONEncoder))
    return OutboxEvent.objects.create(
        type=type,
        aggregate_id=str(aggregate_id),
        payload=payload,
        traceparent=current_traceparent(),
    )
