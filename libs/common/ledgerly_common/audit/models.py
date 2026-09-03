from django.db import models


class AuditEntry(models.Model):
    """Who did what, to whom, when and why. Append-only, also for us."""

    actor_id = models.UUIDField(db_index=True)
    action = models.CharField(max_length=60)
    target_id = models.CharField(max_length=64, db_index=True)
    reason = models.CharField(max_length=300)
    details = models.JSONField(default=dict)
    ip_address = models.GenericIPAddressField(null=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        verbose_name_plural = "audit entries"

    def __str__(self):
        return f"{self.action} {self.target_id}"
