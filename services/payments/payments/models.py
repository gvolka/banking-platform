import uuid

from django.db import models
from django.db.models import Q


class Payee(models.Model):
    """Someone a customer pays, saved after checking the name against the account."""

    class NameCheck(models.TextChoices):
        MATCH = "match"
        CLOSE_MATCH = "close_match"
        NO_MATCH = "no_match"
        UNAVAILABLE = "unavailable"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer_id = models.UUIDField()
    name = models.CharField(max_length=120)
    sort_code = models.CharField(max_length=6)
    account_number = models.CharField(max_length=8)
    account_id = models.UUIDField()
    currency = models.CharField(max_length=3)
    name_check = models.CharField(max_length=12, choices=NameCheck)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(
                name="payee_saved_once", fields=["customer_id", "sort_code", "account_number"]
            )
        ]

    def __str__(self):
        return str(self.id)


class StandingOrder(models.Model):
    """The same payment, made again every week or month until the customer stops it."""

    class Frequency(models.TextChoices):
        WEEKLY = "weekly"
        MONTHLY = "monthly"

    class Status(models.TextChoices):
        ACTIVE = "active"
        CANCELLED = "cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer_id = models.UUIDField(db_index=True)
    source_account_id = models.UUIDField()
    payee = models.ForeignKey(Payee, on_delete=models.CASCADE)
    amount_minor = models.BigIntegerField()
    reference = models.CharField(max_length=18, blank=True)
    frequency = models.CharField(max_length=7, choices=Frequency)
    first_date = models.DateField()
    # Counts from first_date, so "the 31st" doesn't drift to the 28th after February
    payments_made = models.PositiveIntegerField(default=0)
    next_date = models.DateField()
    status = models.CharField(max_length=9, choices=Status, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["next_date", "id"]
        constraints = [
            models.CheckConstraint(
                name="standing_order_is_positive", condition=Q(amount_minor__gt=0)
            )
        ]

    def __str__(self):
        return f"{self.frequency} {self.id}"


class FxQuote(models.Model):
    """A price we promised a customer for a short while."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer_id = models.UUIDField()
    sell_account_id = models.UUIDField()
    sell_currency = models.CharField(max_length=3)
    sell_minor = models.BigIntegerField()
    buy_account_id = models.UUIDField()
    buy_currency = models.CharField(max_length=3)
    buy_minor = models.BigIntegerField()
    revenue_minor = models.BigIntegerField()
    rate = models.DecimalField(max_digits=12, decimal_places=6)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                name="fx_amounts_make_sense",
                condition=Q(sell_minor__gt=0, buy_minor__gt=0, revenue_minor__gte=0),
            )
        ]

    def __str__(self):
        return f"{self.sell_currency}/{self.buy_currency} {self.rate}"


class Payment(models.Model):
    class Kind(models.TextChoices):
        TRANSFER = "transfer"
        FX = "fx"

    class Status(models.TextChoices):
        CREATED = "created"
        RISK_CHECK = "risk_check"
        IN_REVIEW = "in_review"
        HOLD_PLACED = "hold_placed"
        POSTED = "posted"
        REVERSED = "reversed"
        REJECTED = "rejected"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=10, choices=Kind, default=Kind.TRANSFER)
    customer_id = models.UUIDField()
    source_account_id = models.UUIDField()
    destination_account_id = models.UUIDField()
    amount_minor = models.BigIntegerField()
    currency = models.CharField(max_length=3)
    between_own_accounts = models.BooleanField(default=False)
    # What each side sees on their statement
    source_text = models.CharField(max_length=140, blank=True)
    destination_text = models.CharField(max_length=140, blank=True)

    # Change this with services.states.move_to, which also writes the history
    status = models.CharField(max_length=12, choices=Status, default=Status.CREATED)
    failure_code = models.CharField(max_length=40, blank=True)
    hold_id = models.UUIDField(null=True, blank=True)
    journal_id = models.UUIDField(null=True, blank=True)
    reversal_journal_id = models.UUIDField(null=True, blank=True)
    # Whoever is working on this payment right now has it until then
    leased_until = models.DateTimeField(null=True, blank=True)
    standing_order = models.ForeignKey(
        StandingOrder, null=True, blank=True, on_delete=models.SET_NULL
    )
    due_date = models.DateField(null=True, blank=True)
    # One-to-one, so the database itself stops a quote from being used twice
    quote = models.OneToOneField(
        "FxQuote", null=True, blank=True, on_delete=models.PROTECT, related_name="payment"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["customer_id", "-created_at"], name="payment_customer_newest"),
            models.Index(
                fields=["updated_at"],
                name="payment_unfinished",
                condition=Q(status__in=["created", "risk_check", "hold_placed"]),
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                name="standing_order_pays_once_a_day_due", fields=["standing_order", "due_date"]
            ),
            models.CheckConstraint(name="payment_is_positive", condition=Q(amount_minor__gt=0)),
            models.CheckConstraint(
                name="posted_payments_have_a_journal",
                condition=~Q(status__in=["posted", "reversed"]) | Q(journal_id__isnull=False),
            ),
            models.CheckConstraint(
                name="reversed_payments_have_a_reversal",
                condition=~Q(status="reversed") | Q(reversal_journal_id__isnull=False),
            ),
        ]

    def __str__(self):
        return f"{self.kind} {self.id} {self.status}"


class PaymentEvent(models.Model):
    """One step in a payment's life. Append-only, so its whole history can be replayed."""

    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="events")
    from_status = models.CharField(max_length=12, blank=True)
    to_status = models.CharField(max_length=12, choices=Payment.Status)
    reason = models.CharField(max_length=200, blank=True)
    actor = models.CharField(max_length=60, default="system")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.from_status} -> {self.to_status}"


class IdempotencyKey(models.Model):
    """Remembers a request, so sending it again gives the first answer and pays only once."""

    customer_id = models.UUIDField()
    key = models.UUIDField()
    request_hash = models.CharField(max_length=64)
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="+")
    # Empty until the payment has an outcome worth repeating
    response_status = models.PositiveSmallIntegerField(null=True, blank=True)
    response_body = models.JSONField(null=True, blank=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(name="one_use_per_key", fields=["customer_id", "key"])
        ]

    def __str__(self):
        return str(self.key)


class TopUp(models.Model):
    """Money coming in from a card. The card number itself never comes near us."""

    class Status(models.TextChoices):
        PENDING = "pending"
        SUCCEEDED = "succeeded"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer_id = models.UUIDField()
    idempotency_key = models.UUIDField()
    account_id = models.UUIDField()
    amount_minor = models.BigIntegerField()
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=9, choices=Status, default=Status.PENDING)
    # Empty until the provider has answered
    provider_reference = models.CharField(max_length=80, blank=True)
    journal_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(name="topup_is_positive", condition=Q(amount_minor__gt=0)),
            models.UniqueConstraint(
                name="topup_once_per_key", fields=["customer_id", "idempotency_key"]
            ),
            models.CheckConstraint(
                name="succeeded_topups_have_a_journal",
                condition=~Q(status="succeeded") | Q(journal_id__isnull=False),
            ),
        ]

    def __str__(self):
        return f"{self.status} {self.id}"


class FakeCharge(models.Model):
    """What Stripe would remember, for running without a Stripe account."""

    reference = models.CharField(max_length=80, primary_key=True)
    topup_id = models.UUIDField(unique=True)
    amount_minor = models.BigIntegerField()
    currency = models.CharField(max_length=3)
    succeeded = models.BooleanField()
    webhook_delivered = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.reference
