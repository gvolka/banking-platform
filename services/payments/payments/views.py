import uuid

from django.conf import settings
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from ledgerly_common.user_auth import IsCustomer, IsVerifiedCustomer
from rest_framework import generics, status
from rest_framework.pagination import CursorPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from payments.errors import KeyMissing, PaymentFailed, StepUpNeeded, StillWorking
from payments.models import Payee, Payment, StandingOrder, TopUp
from payments.serializers import (
    AddPayeeSerializer,
    CheckPayeeSerializer,
    ExchangeSerializer,
    FxQuoteSerializer,
    NameCheckSerializer,
    PayeeSerializer,
    PaymentDetailSerializer,
    PaymentSerializer,
    StandingOrderSerializer,
    StartTopUpSerializer,
    TopUpSerializer,
    TransferSerializer,
)
from payments.services import (
    cards,
    engine,
    fx,
    idempotency,
    payees,
    standing_orders,
    topups,
    transfers,
)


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


def check_step_up(user, amount_minor):
    """A stolen session alone shouldn't be enough to send a large amount away."""
    threshold = settings.STEP_UP_AMOUNT_MINOR
    if amount_minor >= threshold and not user.confirmed_mfa_within(settings.STEP_UP_LASTS_SECONDS):
        raise StepUpNeeded(threshold_minor=threshold)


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


def idempotency_key(request):
    try:
        return uuid.UUID(request.headers.get("Idempotency-Key", ""))
    except ValueError:
        raise KeyMissing() from None


class PayOnceAPI:
    """Mix in to a view that starts a payment, to make its POST safe to send again."""

    permission_classes = [IsVerifiedCustomer]

    def pay_once(self, data, prepare):
        customer_id = self.request.user.customer_id
        key = idempotency_key(self.request)
        request_hash = idempotency.hash_request(self.request.path, data)

        if saved := idempotency.saved_response(customer_id, key, request_hash):
            code, body = saved
            return Response(body, status=code, headers={"Idempotent-Replayed": "true"})

        # Known key but no answer yet: the first attempt was cut short, so pick it up again
        record = idempotency.find(customer_id, key, request_hash)
        if record is None:
            fields = prepare(customer_id=customer_id, **data)
            self.check_step_up(fields)
            record = idempotency.create_payment(customer_id, key, request_hash, fields)

        payment = record.payment
        if not engine.advance(payment):
            raise StillWorking()
        code, body = payment_result(payment)
        if payment.status not in engine.UNFINISHED:
            body = idempotency.save_response(record, code, body)
        return Response(body, status=code)

    def check_step_up(self, fields):
        if not fields["between_own_accounts"]:
            check_step_up(self.request.user, fields["amount_minor"])


IDEMPOTENCY_KEY = OpenApiParameter(
    "Idempotency-Key",
    OpenApiTypes.UUID,
    OpenApiParameter.HEADER,
    required=True,
    description="A new UUID for each payment. Send the same one again to retry safely.",
)


class TransfersView(PayOnceAPI, APIView):
    @extend_schema(
        parameters=[IDEMPOTENCY_KEY],
        request=TransferSerializer,
        responses={201: PaymentSerializer, 202: PaymentSerializer},
    )
    def post(self, request):
        return self.pay_once(validated(TransferSerializer, request), transfers.prepare)


class FxQuotesView(APIView):
    permission_classes = [IsVerifiedCustomer]

    @extend_schema(request=FxQuoteSerializer, responses={201: FxQuoteSerializer})
    def post(self, request):
        data = validated(FxQuoteSerializer, request)
        quote = fx.quote(customer_id=request.user.customer_id, **data)
        return Response(FxQuoteSerializer(quote).data, status=status.HTTP_201_CREATED)


class FxExchangesView(PayOnceAPI, APIView):
    @extend_schema(
        parameters=[IDEMPOTENCY_KEY],
        request=ExchangeSerializer,
        responses={201: PaymentSerializer, 202: PaymentSerializer},
    )
    def post(self, request):
        return self.pay_once(validated(ExchangeSerializer, request), fx.prepare)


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


class MyStandingOrdersMixin:
    permission_classes = [IsVerifiedCustomer]
    serializer_class = StandingOrderSerializer
    pagination_class = None

    def get_queryset(self):
        return StandingOrder.objects.filter(
            customer_id=self.request.user.customer_id, status=StandingOrder.Status.ACTIVE
        ).select_related("payee")


class StandingOrdersView(MyStandingOrdersMixin, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        check_step_up(self.request.user, serializer.validated_data["amount_minor"])
        serializer.instance = standing_orders.create(
            customer_id=self.request.user.customer_id, **serializer.validated_data
        )


class StandingOrderView(MyStandingOrdersMixin, generics.DestroyAPIView):
    def perform_destroy(self, order):
        order.status = StandingOrder.Status.CANCELLED
        order.save()


class MyTopUpsMixin:
    permission_classes = [IsVerifiedCustomer]
    serializer_class = TopUpSerializer
    pagination_class = None

    def get_queryset(self):
        return TopUp.objects.filter(customer_id=self.request.user.customer_id)


class TopUpsView(MyTopUpsMixin, generics.GenericAPIView):
    @extend_schema(
        parameters=[IDEMPOTENCY_KEY],
        request=StartTopUpSerializer,
        responses={202: TopUpSerializer},
    )
    def post(self, request):
        topup = topups.start(
            customer_id=request.user.customer_id,
            key=idempotency_key(request),
            **validated(StartTopUpSerializer, request),
        )
        return Response(TopUpSerializer(topup).data, status=status.HTTP_202_ACCEPTED)


class TopUpView(MyTopUpsMixin, generics.RetrieveAPIView):
    pass


class StripeWebhookView(APIView):
    """Open to the internet, so the signature is what decides whether to believe it."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    @extend_schema(exclude=True)
    def post(self, request):
        event = cards.read_webhook(request.body, request.headers.get("Stripe-Signature", ""))
        topups.handle_webhook(event)
        return Response({"received": True})


class ExportView(APIView):
    """Our part of "export my data". Identity collects it from every service."""

    permission_classes = [IsCustomer]

    @extend_schema(responses=dict)
    def get(self, request):
        mine = {"customer_id": request.user.customer_id}
        payments = Payment.objects.filter(**mine).prefetch_related("events")
        return Response(
            {
                "payees": PayeeSerializer(Payee.objects.filter(**mine), many=True).data,
                "standing_orders": StandingOrderSerializer(
                    StandingOrder.objects.filter(**mine).select_related("payee"), many=True
                ).data,
                "topups": TopUpSerializer(TopUp.objects.filter(**mine), many=True).data,
                "payments": PaymentDetailSerializer(payments, many=True).data,
            }
        )
