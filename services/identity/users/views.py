from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from users.models import User
from users.serializers import SignUpSerializer, UserSerializer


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
