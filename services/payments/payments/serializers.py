from rest_framework import serializers

from payments.models import Payee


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
