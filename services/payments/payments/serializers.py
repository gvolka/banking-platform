from django.utils import timezone
from rest_framework import serializers

from payments.models import (
    FxQuote,
    Payee,
    Payment,
    PaymentEvent,
    StandingOrder,
    TopUp,
)


class CheckPayeeSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    sort_code = serializers.RegexField(r"^\d{6}$")
    account_number = serializers.RegexField(r"^\d{8}$")


class AddPayeeSerializer(CheckPayeeSerializer):
    accept_mismatch = serializers.BooleanField(default=False)


class NameCheckSerializer(serializers.Serializer):
    name_check = serializers.ChoiceField(Payee.NameCheck)
    suggested_name = serializers.CharField(allow_blank=True)


class PayeeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payee
        fields = [
            "id",
            "name",
            "sort_code",
            "account_number",
            "currency",
            "name_check",
            "created_at",
        ]
        read_only_fields = fields


class ReferenceField(serializers.RegexField):
    """What fits on a UK statement: 18 plain characters."""

    def __init__(self, **options):
        super().__init__(
            r"^[\w .,'&/-]*$", max_length=18, required=False, allow_blank=True, **options
        )


class TransferSerializer(serializers.Serializer):
    source_account_id = serializers.UUIDField()
    payee_id = serializers.UUIDField(required=False)
    destination_account_id = serializers.UUIDField(
        required=False, help_text="One of your own accounts. To pay someone else use payee_id."
    )
    amount_minor = serializers.IntegerField(min_value=1, max_value=10**12)
    reference = ReferenceField()

    def validate(self, data):
        if ("payee_id" in data) == ("destination_account_id" in data):
            raise serializers.ValidationError(
                "Send either payee_id or destination_account_id, and not both."
            )
        return data


class PaymentSerializer(serializers.ModelSerializer):
    description = serializers.CharField(source="source_text")

    class Meta:
        model = Payment
        fields = [
            "id",
            "kind",
            "status",
            "failure_code",
            "source_account_id",
            "destination_account_id",
            "amount_minor",
            "currency",
            "description",
            "created_at",
        ]
        read_only_fields = fields


class PaymentEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentEvent
        fields = ["from_status", "to_status", "at"]


class PaymentDetailSerializer(PaymentSerializer):
    events = PaymentEventSerializer(many=True, read_only=True)

    class Meta(PaymentSerializer.Meta):
        fields = [*PaymentSerializer.Meta.fields, "events"]
        read_only_fields = fields


class StandingOrderSerializer(serializers.ModelSerializer):
    payee_id = serializers.UUIDField()
    payee_name = serializers.CharField(source="payee.name", read_only=True)
    currency = serializers.CharField(source="payee.currency", read_only=True)
    amount_minor = serializers.IntegerField(min_value=1, max_value=10**12)
    reference = ReferenceField()

    class Meta:
        model = StandingOrder
        fields = [
            "id",
            "source_account_id",
            "payee_id",
            "payee_name",
            "amount_minor",
            "currency",
            "reference",
            "frequency",
            "first_date",
            "next_date",
            "status",
        ]
        read_only_fields = ["id", "next_date", "status"]

    def validate_first_date(self, day):
        if day < timezone.localdate():
            raise serializers.ValidationError("Choose today or a later day.")
        return day


class StartTopUpSerializer(serializers.Serializer):
    account_id = serializers.UUIDField()
    amount_minor = serializers.IntegerField(min_value=1_00, max_value=2_000_00)
    card = serializers.ChoiceField(
        ["works", "declined"], default="works", help_text="Which of Stripe's test cards to use"
    )


class TopUpSerializer(serializers.ModelSerializer):
    class Meta:
        model = TopUp
        fields = ["id", "account_id", "amount_minor", "currency", "status", "created_at"]
        read_only_fields = fields


class FxQuoteSerializer(serializers.ModelSerializer):
    sell_minor = serializers.IntegerField(min_value=1, max_value=10**10)

    class Meta:
        model = FxQuote
        fields = [
            "id",
            "sell_account_id",
            "sell_currency",
            "sell_minor",
            "buy_account_id",
            "buy_currency",
            "buy_minor",
            "rate",
            "expires_at",
        ]
        read_only_fields = [
            "id",
            "sell_currency",
            "buy_currency",
            "buy_minor",
            "rate",
            "expires_at",
        ]


class ExchangeSerializer(serializers.Serializer):
    quote_id = serializers.UUIDField()
