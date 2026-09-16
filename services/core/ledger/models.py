import secrets
import uuid

from django.db import models
from django.db.models import F, Q

# Not a real UK sort code, so an account number from this app can never reach a real bank.
SORT_CODE = "000000"


class Currency(models.TextChoices):
    GBP = "GBP"
    EUR = "EUR"
    USD = "USD"


def new_account_number():
    return f"{secrets.randbelow(90_000_000) + 10_000_000}"


class Account(models.Model):
    class Kind(models.TextChoices):
        CUSTOMER = "customer"
        SYSTEM = "system"

    class Status(models.TextChoices):
        ACTIVE = "active"
        FROZEN = "frozen"
        CLOSED = "closed"

    class SystemCode(models.TextChoices):
        CARD_CLEARING = "card_clearing"
        FX_CLEARING = "fx_clearing"
        FX_REVENUE = "fx_revenue"
        FEES = "fees"
        SUSPENSE = "suspense"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=10, choices=Kind, default=Kind.CUSTOMER)
    # Customers live in Identity's database, so this is an id and not a foreign key.
    customer_id = models.UUIDField(null=True, blank=True, db_index=True)
    system_code = models.CharField(max_length=20, choices=SystemCode, blank=True)
    name = models.CharField(max_length=60)
    currency = models.CharField(max_length=3, choices=Currency)
    account_number = models.CharField(max_length=8, unique=True, default=new_account_number)
    status = models.CharField(max_length=10, choices=Status, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                name="account_owner_matches_kind",
                condition=Q(kind="customer", customer_id__isnull=False, system_code="")
                | (Q(kind="system", customer_id__isnull=True) & ~Q(system_code="")),
            ),
            models.CheckConstraint(
                name="account_currency_known", condition=Q(currency__in=Currency.values)
            ),
            models.UniqueConstraint(
                name="one_system_account_per_currency",
                fields=["system_code", "currency"],
                condition=Q(kind="system"),
            ),
            # Lets postings point at (id, currency), so a posting can't be in another currency.
            models.UniqueConstraint(name="account_id_currency", fields=["id", "currency"]),
        ]

    def __str__(self):
        return f"{self.name} {self.currency} {self.account_number}"


class JournalEntry(models.Model):
    """One money movement. Its postings always sum to zero, so money only ever moves."""

    class Type(models.TextChoices):
        TRANSFER = "transfer"
        TOPUP = "topup"
        FX = "fx"
        FEE = "fee"
        ADJUSTMENT = "adjustment"
        REVERSAL = "reversal"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    idem_key = models.CharField(max_length=100, unique=True)
    request_hash = models.CharField(max_length=64)
    type = models.CharField(max_length=12, choices=Type)
    description = models.CharField(max_length=140, blank=True)
    # One-to-one, so the database itself refuses to reverse the same entry twice.
    reverses = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="reversed_by"
    )
    posted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "journal entries"
        constraints = [
            models.CheckConstraint(
                name="only_reversals_point_back",
                condition=Q(type="reversal", reverses__isnull=False)
                | (~Q(type="reversal") & Q(reverses__isnull=True)),
            )
        ]

    def __str__(self):
        return f"{self.type} {self.id}"


class Posting(models.Model):
    """One side of an entry. Positive is money in, negative is money out, in pence or cents."""

    journal = models.ForeignKey(JournalEntry, on_delete=models.PROTECT, related_name="postings")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="postings")
    amount_minor = models.BigIntegerField()
    currency = models.CharField(max_length=3, choices=Currency)
    description = models.CharField(max_length=140, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["account", "-id"], name="posting_account_newest")]
        constraints = [
            models.CheckConstraint(name="posting_not_zero", condition=~Q(amount_minor=0))
        ]

    def __str__(self):
        return f"{self.amount_minor} {self.currency}"


class AccountBalance(models.Model):
    """The running balance, updated in the same transaction as the postings it sums up.

    This is the row that gets locked when money moves. It is only a cache: the postings are
    the truth, and reconciliation checks the two still agree.
    """

    account = models.OneToOneField(
        Account, primary_key=True, on_delete=models.PROTECT, related_name="balance"
    )
    ledger_minor = models.BigIntegerField(default=0)
    held_minor = models.BigIntegerField(default=0)
    # Only the bank's own accounts may go below zero.
    allow_negative = models.BooleanField(default=False)
    version = models.PositiveBigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                name="no_overdraft",
                condition=Q(allow_negative=True) | Q(ledger_minor__gte=F("held_minor")),
            ),
            models.CheckConstraint(name="held_not_negative", condition=Q(held_minor__gte=0)),
        ]

    def __str__(self):
        return f"{self.ledger_minor}"

    @property
    def available_minor(self):
        return self.ledger_minor - self.held_minor


class Hold(models.Model):
    """Money set aside for a payment that is on its way. Still in the account, not spendable."""

    class Status(models.TextChoices):
        ACTIVE = "active"
        CAPTURED = "captured"
        RELEASED = "released"
        EXPIRED = "expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    idem_key = models.CharField(max_length=100, unique=True)
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="holds")
    amount_minor = models.BigIntegerField()
    status = models.CharField(max_length=10, choices=Status, default=Status.ACTIVE)
    journal = models.OneToOneField(JournalEntry, null=True, blank=True, on_delete=models.PROTECT)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(name="hold_is_positive", condition=Q(amount_minor__gt=0)),
            models.CheckConstraint(
                name="only_captured_holds_have_a_journal",
                condition=Q(status="captured", journal__isnull=False)
                | (~Q(status="captured") & Q(journal__isnull=True)),
            ),
        ]
        indexes = [
            models.Index(
                fields=["expires_at"], name="active_hold_expiry", condition=Q(status="active")
            )
        ]

    def __str__(self):
        return f"{self.status} {self.amount_minor}"


class Reconciliation(models.Model):
    """The result of one check that the books balance."""

    ran_at = models.DateTimeField(auto_now_add=True)
    ok = models.BooleanField()
    postings_checked = models.BigIntegerField()
    problems = models.JSONField(default=list)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.ran_at:%Y-%m-%d %H:%M} {'ok' if self.ok else 'PROBLEMS'}"
