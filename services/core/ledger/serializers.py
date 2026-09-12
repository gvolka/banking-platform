from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from ledger.models import SORT_CODE, Account, Currency, Hold, JournalEntry, Posting

# Far above any real payment, far below what a bigint can hold.
MAX_AMOUNT = 10**15


class AccountSerializer(serializers.ModelSerializer):
    sort_code = serializers.SerializerMethodField()
    ledger_balance = serializers.IntegerField(source="balance.ledger_minor", read_only=True)
    available_balance = serializers.IntegerField(source="balance.available_minor", read_only=True)

    class Meta:
        model = Account
        fields = [
            "id",
            "customer_id",
            "name",
            "currency",
            "sort_code",
            "account_number",
            "status",
            "ledger_balance",
            "available_balance",
            "created_at",
        ]
        read_only_fields = fields

    @extend_schema_field(str)
    def get_sort_code(self, account):
        return SORT_CODE


class OpenAccountSerializer(serializers.Serializer):
    customer_id = serializers.UUIDField()
    currency = serializers.ChoiceField(choices=Currency)
    name = serializers.CharField(max_length=60)


class SystemAccountSerializer(serializers.Serializer):
    code = serializers.ChoiceField(choices=Account.SystemCode)
    currency = serializers.ChoiceField(choices=Currency)


class LineSerializer(serializers.Serializer):
    account_id = serializers.UUIDField()
    amount_minor = serializers.IntegerField(min_value=-MAX_AMOUNT, max_value=MAX_AMOUNT)
    description = serializers.CharField(max_length=140, default="", allow_blank=True)


class PostJournalSerializer(serializers.Serializer):
    idem_key = serializers.CharField(max_length=100)
    type = serializers.ChoiceField(
        choices=[choice for choice in JournalEntry.Type.choices if choice[0] != "reversal"]
    )
    description = serializers.CharField(max_length=140, default="", allow_blank=True)
    lines = LineSerializer(many=True, min_length=2, max_length=20)
    hold_id = serializers.UUIDField(required=False)


class PlaceHoldSerializer(serializers.Serializer):
    idem_key = serializers.CharField(max_length=100)
    account_id = serializers.UUIDField()
    customer_id = serializers.UUIDField()
    amount_minor = serializers.IntegerField(min_value=1, max_value=MAX_AMOUNT)
    expires_in = serializers.IntegerField(min_value=1, max_value=7 * 24 * 3600, default=3600)


class HoldSerializer(serializers.ModelSerializer):
    class Meta:
        model = Hold
        fields = ["id", "account_id", "amount_minor", "status", "expires_at"]


class ReverseJournalSerializer(serializers.Serializer):
    idem_key = serializers.CharField(max_length=100)
    description = serializers.CharField(max_length=140, default="", allow_blank=True)


class PostingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Posting
        fields = ["id", "account_id", "amount_minor", "currency", "description"]


class JournalSerializer(serializers.ModelSerializer):
    postings = PostingSerializer(many=True, read_only=True)

    class Meta:
        model = JournalEntry
        fields = ["id", "type", "description", "reverses_id", "posted_at", "postings"]


class CreateMyAccountSerializer(serializers.Serializer):
    currency = serializers.ChoiceField(choices=Currency)
    name = serializers.CharField(max_length=60)


class TransactionFilterSerializer(serializers.Serializer):
    q = serializers.CharField(max_length=60, required=False, help_text="Part of the description")
    direction = serializers.ChoiceField(["in", "out"], required=False)
    since = serializers.DateField(required=False)
    until = serializers.DateField(required=False, help_text="Including this day")


class TransactionSerializer(serializers.ModelSerializer):
    type = serializers.CharField(source="journal.type", read_only=True)

    class Meta:
        model = Posting
        fields = [
            "id",
            "journal_id",
            "type",
            "amount_minor",
            "currency",
            "description",
            "created_at",
        ]
        read_only_fields = fields
