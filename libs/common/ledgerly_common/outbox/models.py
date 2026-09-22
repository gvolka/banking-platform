import uuid

from django.db import models
from django.db.models import Q


class OutboxEvent(models.Model):
    """An event waiting to be published, saved together with the change it tells about."""

    event_id = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    type = models.CharField(max_length=60)
    # Events about the same thing keep their order
    aggregate_id = models.CharField(max_length=64)
    payload = models.JSONField()
    # The trace that caused the event, so whoever reads it can carry the trace on
    traceparent = models.CharField(max_length=55, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["id"], name="outbox_unpublished", condition=Q(published_at=None))
        ]

    def __str__(self):
        return f"{self.type} {self.event_id}"
