from datetime import date

from rest_framework import serializers

from kyc.models import CustomerProfile


class SubmitKycSerializer(serializers.Serializer):
    full_name = serializers.RegexField(
        r"^[^\W\d_][^\d_]*\s+[^\d_]*[^\W\d_]\.?$",
        max_length=120,
        error_messages={"invalid": "Enter your first and last name, as on your passport."},
    )
    date_of_birth = serializers.DateField()
    address = serializers.CharField(max_length=300)

    def validate_date_of_birth(self, born):
        today = date.today()
        age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        if not 18 <= age <= 120:
            raise serializers.ValidationError("You need to be 18 or over to open an account.")
        return born


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerProfile
        fields = ["full_name", "date_of_birth", "address", "kyc_status", "created_at"]
        read_only_fields = fields


class NameSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)


class NameMatchSerializer(serializers.Serializer):
    result = serializers.ChoiceField(["match", "close_match", "no_match", "unavailable"])
    name = serializers.CharField(allow_blank=True)
