from drf_spectacular.utils import extend_schema
from ledgerly_common.user_auth import IsVerifiedCustomer
from rest_framework import generics, status
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from payments.errors import PaymentFailed
from payments.models import Payee, Payment
from payments.serializers import (
    AddPayeeSerializer,
    CheckPayeeSerializer,
    NameCheckSerializer,
    PayeeSerializer,
    PaymentDetailSerializer,
    PaymentSerializer,
    TransferSerializer,
)
from payments.services import engine, payees, states, transfers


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


def payment_result(payment):
    """The status code and body that tell the customer how their payment went."""
    body = PaymentSerializer(payment).data
    if payment.status == Payment.Status.POSTED:
        return status.HTTP_201_CREATED, body
    if payment.status in (Payment.Status.FAILED, Payment.Status.REJECTED):
        error = PaymentFailed(code=payment.failure_code or None)
        details = {"payment_id": str(payment.id)}
        body = {"error": {"code": error.code, "message": str(error.detail), "details": details}}
        return error.status_code, body
    # Accepted, but still on its way or waiting for a person to look at it
    return status.HTTP_202_ACCEPTED, body


class TransfersView(APIView):
    permission_classes = [IsVerifiedCustomer]

    @extend_schema(
        request=TransferSerializer, responses={201: PaymentSerializer, 202: PaymentSerializer}
    )
    def post(self, request):
        data = validated(TransferSerializer, request)
        fields = transfers.prepare(customer_id=request.user.customer_id, **data)
        payment = states.create(**fields)
        engine.advance(payment)
        code, body = payment_result(payment)
        return Response(body, status=code)


class NewestFirst(CursorPagination):
    page_size = 25
    ordering = ("-created_at", "-id")


class MyPaymentsMixin:
    permission_classes = [IsVerifiedCustomer]

    def get_queryset(self):
        return Payment.objects.filter(customer_id=self.request.user.customer_id)


class PaymentsView(MyPaymentsMixin, generics.ListAPIView):
    serializer_class = PaymentSerializer
    pagination_class = NewestFirst


class PaymentView(MyPaymentsMixin, generics.RetrieveAPIView):
    serializer_class = PaymentDetailSerializer
