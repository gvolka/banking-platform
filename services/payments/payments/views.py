from drf_spectacular.utils import extend_schema
from ledgerly_common.user_auth import IsVerifiedCustomer
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from payments.models import Payee
from payments.serializers import (
    AddPayeeSerializer,
    CheckPayeeSerializer,
    NameCheckSerializer,
    PayeeSerializer,
)
from payments.services import payees


def validated(serializer_class, request):
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class CheckPayeeView(APIView):
    permission_classes = [IsVerifiedCustomer]

    @extend_schema(request=CheckPayeeSerializer, responses=NameCheckSerializer)
    def post(self, request):
        _, name_check, suggested = payees.check(**validated(CheckPayeeSerializer, request))
        return Response({"name_check": name_check, "suggested_name": suggested})


class MyPayeesMixin:
    permission_classes = [IsVerifiedCustomer]
    serializer_class = PayeeSerializer
    pagination_class = None

    def get_queryset(self):
        return Payee.objects.filter(customer_id=self.request.user.customer_id)


class PayeesView(MyPayeesMixin, generics.ListAPIView):
    @extend_schema(request=AddPayeeSerializer, responses={201: PayeeSerializer})
    def post(self, request):
        data = validated(AddPayeeSerializer, request)
        payee = payees.add(customer_id=request.user.customer_id, **data)
        return Response(PayeeSerializer(payee).data, status=status.HTTP_201_CREATED)


class PayeeView(MyPayeesMixin, generics.DestroyAPIView):
    pass
