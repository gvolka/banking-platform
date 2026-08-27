from django.apps import AppConfig


class OutboxConfig(AppConfig):
    name = "ledgerly_common.outbox"
    label = "outbox"
    default_auto_field = "django.db.models.BigAutoField"
