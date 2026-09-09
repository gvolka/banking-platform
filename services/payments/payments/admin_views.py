from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from ledgerly_common.audit.api import AdminAction
from ledgerly_common.user_auth import IsAdmin
from rest_framework import serializers
from rest_framework.generics import ListAPIView, RetrieveAPIView

from payments.models import Payment, PaymentEvent
from payments.serializers import PaymentSerializer
from payments.services import engine
from payments.views import NewestFirst


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentEvent
        fields = ["from_status", "to_status", "reason", "actor", "at"]


class AdminPaymentSerializer(PaymentSerializer):
    events = EventSerializer(many=True, read_only=True)

    class Meta(PaymentSerializer.Meta):
        fields = [
            *PaymentSerializer.Meta.fields,
            "customer_id",
            "journal_id",
            "reversal_journal_id",
            "events",
        ]
        read_only_fields = fields


class FilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(Payment.Status, required=False)
    customer_id = serializers.UUIDField(required=False)


class PaymentsView(ListAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AdminPaymentSerializer
    pagination_class = NewestFirst
    queryset = Payment.objects.none()

    def get_queryset(self):
        filters = FilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        return Payment.objects.filter(**filters.validated_data).prefetch_related("events")

    @extend_schema(
        parameters=[
            OpenApiParameter("status", enum=Payment.Status.values),
            OpenApiParameter("customer_id"),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class PaymentView(RetrieveAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AdminPaymentSerializer
    queryset = Payment.objects.prefetch_related("events")


class PaymentAction(AdminAction):
    result_serializer = AdminPaymentSerializer
    run = None

    def act(self, pk, reason):
        payment = get_object_or_404(Payment, pk=pk)
        type(self).run(payment, actor=str(self.request.user.id), reason=reason)
        return payment


class ApproveView(PaymentAction):
    action = "payment.approved"
    run = engine.approve


class RejectView(PaymentAction):
    action = "payment.rejected"
    run = engine.reject


class ReverseView(PaymentAction):
    action = "payment.reversed"
    run = engine.reverse
