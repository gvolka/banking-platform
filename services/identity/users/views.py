from django.contrib.auth import authenticate
from django.db import transaction
from drf_spectacular.utils import extend_schema
from ledgerly_common.outbox.events import emit
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from users.errors import LoginFailed, SessionExpired
from users.models import User
from users.serializers import (
    AccessSerializer,
    ChangePasswordSerializer,
    CodeSerializer,
    DisableMfaSerializer,
    EnrolmentSerializer,
    ForgotPasswordSerializer,
    LoginResultSerializer,
    LoginSerializer,
    MfaEnabledSerializer,
    MfaLoginSerializer,
    RefreshSerializer,
    ResetPasswordSerializer,
    SignUpSerializer,
    TokensSerializer,
    UserSerializer,
)
from users.services import mfa, passwords, tokens
from users.throttles import LoginPerEmail, LoginPerIP


def validated(serializer_class, request):
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class SignUpView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginPerIP]

    @extend_schema(request=SignUpSerializer, responses={201: UserSerializer})
    def post(self, request):
        data = validated(SignUpSerializer, request)
        with transaction.atomic():
            user = User.objects.create_user(**data)
            emit("UserRegistered", user.id, email=user.email)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginPerIP, LoginPerEmail]

    @extend_schema(request=LoginSerializer, responses=LoginResultSerializer)
    def post(self, request):
        user = authenticate(request, **validated(LoginSerializer, request))
        if user is None:
            raise LoginFailed()
        if mfa.is_enabled(user):
            mfa_token = str(tokens.MfaToken.for_user(user))
            return Response({"mfa_required": True, "mfa_token": mfa_token})
        return Response({"mfa_required": False, **tokens.start_session(user)})


class MfaLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginPerIP]

    @extend_schema(request=MfaLoginSerializer, responses=TokensSerializer)
    def post(self, request):
        data = validated(MfaLoginSerializer, request)
        user = tokens.user_from_mfa_token(data["mfa_token"])
        mfa.check(user, data["code"])
        return Response(tokens.start_session(user, mfa=True))


class RefreshView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=RefreshSerializer, responses=TokensSerializer)
    def post(self, request):
        return Response(tokens.refresh_session(validated(RefreshSerializer, request)["refresh"]))


class LogoutView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=RefreshSerializer, responses={204: None})
    def post(self, request):
        tokens.end_session(validated(RefreshSerializer, request)["refresh"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class CurrentUserAPI:
    """Mix in to a view that needs the logged-in user's own row, not just their token."""

    def current_user(self):
        user = User.objects.filter(id=self.request.user.id, is_active=True).first()
        if user is None:
            raise SessionExpired()
        return user


class MeView(CurrentUserAPI, APIView):
    @extend_schema(responses=UserSerializer)
    def get(self, request):
        return Response(UserSerializer(self.current_user()).data)


class StepUpView(CurrentUserAPI, APIView):
    """Type a fresh code mid-session, to approve something sensitive like a large payment."""

    @extend_schema(request=CodeSerializer, responses=AccessSerializer)
    def post(self, request):
        user = self.current_user()
        mfa.check(user, validated(CodeSerializer, request)["code"])
        return Response({"access": tokens.confirm_mfa(user)})


class EnrolMfaView(CurrentUserAPI, APIView):
    @extend_schema(request=None, responses=EnrolmentSerializer)
    def post(self, request):
        return Response(mfa.enrol(self.current_user()))


class ConfirmMfaView(CurrentUserAPI, APIView):
    @extend_schema(request=CodeSerializer, responses=MfaEnabledSerializer)
    def post(self, request):
        user = self.current_user()
        backup_codes = mfa.confirm(user, validated(CodeSerializer, request)["code"])
        return Response({"backup_codes": backup_codes, "access": tokens.confirm_mfa(user)})


class DisableMfaView(CurrentUserAPI, APIView):
    @extend_schema(request=DisableMfaSerializer, responses={204: None})
    def post(self, request):
        user, data = self.current_user(), validated(DisableMfaSerializer, request)
        if not user.check_password(data["password"]):
            raise LoginFailed("The password is wrong.")
        mfa.check(user, data["code"])
        mfa.disable(user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginPerIP, LoginPerEmail]

    @extend_schema(request=ForgotPasswordSerializer, responses={202: None})
    def post(self, request):
        """Always answers the same, so it can't be used to find out who banks here."""
        passwords.send_reset_link(validated(ForgotPasswordSerializer, request)["email"])
        return Response(status=status.HTTP_202_ACCEPTED)


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginPerIP]

    @extend_schema(request=ResetPasswordSerializer, responses={204: None})
    def post(self, request):
        passwords.reset(**validated(ResetPasswordSerializer, request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordView(CurrentUserAPI, APIView):
    @extend_schema(request=ChangePasswordSerializer, responses={204: None})
    def post(self, request):
        user, data = self.current_user(), validated(ChangePasswordSerializer, request)
        if not user.check_password(data["current_password"]):
            raise LoginFailed("The current password is wrong.")
        passwords.change(user, data["new_password"])
        return Response(status=status.HTTP_204_NO_CONTENT)
