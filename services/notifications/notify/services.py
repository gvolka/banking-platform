from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from notify.messages import messages_for
from notify.models import Contact, Notification, ProcessedEvent


@transaction.atomic
def handle(event):
    """Write down what has to be sent for an event. Returns False if we had seen it already."""
    _, is_new = ProcessedEvent.objects.get_or_create(event_id=event["event_id"])
    if not is_new:
        return False
    if event["type"] == "UserRegistered":
        Contact.objects.update_or_create(
            customer_id=event["aggregate_id"], defaults={"email": event["payload"]["email"]}
        )
    Notification.objects.bulk_create(
        Notification(customer_id=customer_id, subject=subject, body=body)
        for customer_id, subject, body in messages_for(event)
    )
    return True


def send_waiting(limit=100):
    """Email everything not sent yet. If the mail server is down they simply stay waiting."""
    sent = 0
    reachable = Contact.objects.values("customer_id")
    waiting = Notification.objects.filter(sent_at=None, customer_id__in=reachable)
    for notification in waiting.order_by("id")[:limit]:
        with transaction.atomic():
            row = (
                Notification.objects.select_for_update(skip_locked=True)
                .filter(id=notification.id, sent_at=None)
                .first()
            )
            if row is None:
                continue  # another worker has it
            contact = Contact.objects.get(customer_id=row.customer_id)
            send_mail(row.subject, row.body, None, [contact.email])
            row.sent_at = timezone.now()
            row.save()
            sent += 1
    return sent
