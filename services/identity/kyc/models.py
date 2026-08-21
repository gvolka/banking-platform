from django.conf import settings
from django.db import models
from ledgerly_common.fields import EncryptedTextField


class CustomerProfile(models.Model):
    """Who the customer says they are, and whether we have checked."""

    class Status(models.TextChoices):
        APPROVED = "approved"
        REJECTED = "rejected"
        IN_REVIEW = "in_review"

    class Risk(models.TextChoices):
        LOW = "low"
        HIGH = "high"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        primary_key=True,
        on_delete=models.PROTECT,
        related_name="profile",
    )
    full_name = EncryptedTextField()
    date_of_birth = EncryptedTextField()
    address = EncryptedTextField()
    kyc_status = models.CharField(max_length=10, choices=Status)
    risk_rating = models.CharField(max_length=4, choices=Risk, default=Risk.LOW)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user_id} {self.kyc_status}"


class KycCheck(models.Model):
    """What the provider answered, kept as evidence."""

    profile = models.ForeignKey(CustomerProfile, on_delete=models.PROTECT, related_name="checks")
    provider = models.CharField(max_length=20)
    provider_reference = models.CharField(max_length=64)
    outcome = models.CharField(max_length=10, choices=CustomerProfile.Status)
    reasons = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.provider} {self.outcome}"
