from django.contrib.auth import authenticate
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from users.errors import LoginFailed, SessionExpired
from users.models import User
from users.serializers import (
    LoginSerializer,
    RefreshSerializer,
    SignUpSerializer,
    TokensSerializer,
    UserSerializer,
)
from users.services import tokens


def validated(serializer_class, request):
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class SignUpView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=SignUpSerializer, responses={201: UserSerializer})
    def post(self, request):
        user = User.objects.create_user(**validated(SignUpSerializer, request))
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=LoginSerializer, responses=TokensSerializer)
    def post(self, request):
        user = authenticate(request, **validated(LoginSerializer, request))
        if user is None:
            raise LoginFailed()
        return Response(tokens.start_session(user))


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
