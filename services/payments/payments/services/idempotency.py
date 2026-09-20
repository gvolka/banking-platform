"""Makes it safe to send the same payment request twice.

Postgres is what guarantees it: the key and its payment are saved in one transaction, under a
unique constraint. Redis only answers repeats faster, so losing it costs speed and not safety.
"""

import hashlib
import json
from datetime import timedelta

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.utils.encoders import JSONEncoder

from payments.errors import KeyReused, QuoteUsed
from payments.models import IdempotencyKey
from payments.services import states

LIFETIME = timedelta(hours=24)


def hash_request(path, data):
    body = json.dumps([path, data], sort_keys=True, cls=JSONEncoder)
    return hashlib.sha256(body.encode()).hexdigest()


def saved_response(customer_id, key, request_hash):
    """The first answer to this request, or None if there isn't one yet."""
    found = cache.get(_cache_key(customer_id, key))
    if found is None:
        record = find(customer_id, key, request_hash)
        if record is None or record.response_status is None:
            return None
        found = (record.request_hash, record.response_status, record.response_body)
        cache.set(_cache_key(customer_id, key), found, _seconds_left(record))
    if found[0] != request_hash:
        raise KeyReused()
    return found[1:]


def find(customer_id, key, request_hash):
    record = (
        IdempotencyKey.objects.select_related("payment")
        .filter(customer_id=customer_id, key=key, expires_at__gt=timezone.now())
        .first()
    )
    if record and record.request_hash != request_hash:
        raise KeyReused()
    return record


def create_payment(customer_id, key, request_hash, fields):
    """Save the key and its payment together. If a twin request got there first, use its."""
    IdempotencyKey.objects.filter(
        customer_id=customer_id, key=key, expires_at__lte=timezone.now()
    ).delete()
    try:
        with transaction.atomic():
            return IdempotencyKey.objects.create(
                customer_id=customer_id,
                key=key,
                request_hash=request_hash,
                payment=states.create(**fields),
                expires_at=timezone.now() + LIFETIME,
            )
    except IntegrityError:
        record = find(customer_id, key, request_hash)
        if record is None:
            if "quote" in fields:
                raise QuoteUsed() from None
            raise
        return record


def save_response(record, status, body):
    # Exactly what the first caller got, dates and all
    body = json.loads(json.dumps(body, cls=JSONEncoder))
    # Only fill it in once: the first answer is the one that gets repeated
    IdempotencyKey.objects.filter(id=record.id, response_status=None).update(
        response_status=status, response_body=body
    )
    return body


def purge():
    """Forget expired keys. The payments themselves are kept."""
    return IdempotencyKey.objects.filter(expires_at__lte=timezone.now()).delete()[0]


def _cache_key(customer_id, key):
    return f"idempotency:{customer_id}:{key}"


def _seconds_left(record):
    return max(1, int((record.expires_at - timezone.now()).total_seconds()))
