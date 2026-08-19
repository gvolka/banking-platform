from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from users.models import User
from users.services import mfa


def check_password_strength(password, user, field):
    try:
        validate_password(password, user=user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({field: list(error.messages)}) from error


class SignUpSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)

    def validate_email(self, email):
        email = email.strip().lower()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("There is already an account with this email.")
        return email

    def validate(self, data):
        check_password_strength(data["password"], User(email=data["email"]), "password")
        return data


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    uid = serializers.UUIDField()
    token = serializers.CharField(max_length=200)
    new_password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField(max_length=4096)


class TokensSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()


class LoginResultSerializer(serializers.Serializer):
    """Tokens, or an mfa_token to send back with a one-time code."""

    mfa_required = serializers.BooleanField()
    mfa_token = serializers.CharField(required=False)
    access = serializers.CharField(required=False)
    refresh = serializers.CharField(required=False)


class CodeSerializer(serializers.Serializer):
    # Six digits from an app, or a longer backup code
    code = serializers.CharField(max_length=16)


class MfaLoginSerializer(CodeSerializer):
    mfa_token = serializers.CharField(max_length=4096)


class DisableMfaSerializer(CodeSerializer):
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)


class AccessSerializer(serializers.Serializer):
    access = serializers.CharField()


class EnrolmentSerializer(serializers.Serializer):
    secret = serializers.CharField()
    otpauth_url = serializers.CharField()


class MfaEnabledSerializer(AccessSerializer):
    backup_codes = serializers.ListField(child=serializers.CharField())


class UserSerializer(serializers.ModelSerializer):
    mfa_enabled = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "role", "mfa_enabled", "created_at"]
        read_only_fields = fields

    def get_mfa_enabled(self, user) -> bool:
        return mfa.is_enabled(user)
