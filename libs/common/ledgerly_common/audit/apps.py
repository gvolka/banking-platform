from django.apps import AppConfig


class AuditConfig(AppConfig):
    name = "ledgerly_common.audit"
    label = "audit"
    default_auto_field = "django.db.models.BigAutoField"
