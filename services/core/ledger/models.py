import secrets
import uuid

from django.db import models
from django.db.models import Q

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
