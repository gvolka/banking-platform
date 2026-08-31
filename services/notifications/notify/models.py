from django.db import models
from django.db.models import Q
from ledgerly_common.fields import EncryptedTextField


class Contact(models.Model):
    """Where to reach a customer. Our own copy, learnt from events, so that a message can go
    out while Identity is down."""

    customer_id = models.UUIDField(primary_key=True)
    email = EncryptedTextField()

    def __str__(self):
        return str(self.customer_id)


class ProcessedEvent(models.Model):
    """Events can arrive twice. This is how we know which ones we have already dealt with."""

    event_id = models.UUIDField(primary_key=True)
    processed_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return str(self.event_id)


class Notification(models.Model):
    customer_id = models.UUIDField(db_index=True)
    subject = models.CharField(max_length=120)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["id"], name="notification_unsent", condition=Q(sent_at=None))
        ]

    def __str__(self):
        return f"{self.customer_id} {self.subject}"
