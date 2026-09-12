from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from ledgerly_common.audit.api import AdminAction, record
from ledgerly_common.user_auth import IsAdmin
from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from users.models import User

from kyc.models import CustomerProfile, KycCheck
from kyc.services import onboarding


class CustomerSerializer(serializers.ModelSerializer):
    """For the list. No name, date of birth or address: looking at those is a separate step."""

    kyc_status = serializers.CharField(source="profile.kyc_status", default=None)
    risk_rating = serializers.CharField(source="profile.risk_rating", default=None)

    class Meta:
        model = User
        fields = ["id", "email", "is_active", "kyc_status", "risk_rating", "created_at"]

    def to_representation(self, user):
        data = super().to_representation(user)
        # They signed up and never got as far as the identity check
        return data | {"kyc_status": data["kyc_status"] or "not_started"}


class CheckSerializer(serializers.ModelSerializer):
    class Meta:
        model = KycCheck
        fields = ["provider", "provider_reference", "outcome", "reasons", "created_at"]


class CustomerDetailSerializer(CustomerSerializer):
    full_name = serializers.CharField(source="profile.full_name", default=None)
    date_of_birth = serializers.CharField(source="profile.date_of_birth", default=None)
    address = serializers.CharField(source="profile.address", default=None)
    checks = CheckSerializer(source="profile.checks", many=True, default=None)

    class Meta(CustomerSerializer.Meta):
        fields = [
            *CustomerSerializer.Meta.fields,
            "full_name",
            "date_of_birth",
            "address",
            "checks",
        ]


class NewestFirst(CursorPagination):
    page_size = 25
    ordering = ("-created_at", "-id")


def customers():
    return User.objects.filter(role=User.Role.CUSTOMER).select_related("profile")


class CustomersView(ListAPIView):
    """Filter with ?kyc_status= and ?email="""

    permission_classes = [IsAdmin]
    serializer_class = CustomerSerializer
    pagination_class = NewestFirst
    queryset = User.objects.none()

    def get_queryset(self):
        found, wanted = customers(), self.request.query_params
        if wanted.get("kyc_status"):
            found = found.filter(profile__kyc_status=wanted["kyc_status"])
        if wanted.get("email"):
            found = found.filter(email__contains=wanted["email"].lower())
        return found


class CustomerView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=CustomerDetailSerializer)
    def get(self, request, pk):
        customer = get_object_or_404(customers(), pk=pk)
        # Reading someone's personal details is an action too
        record(request, "customer.viewed", pk, "Opened the customer page")
        return Response(CustomerDetailSerializer(customer).data)


class DecisionView(AdminAction):
    result_serializer = CustomerDetailSerializer
    outcome = None

    def act(self, pk, reason):
        onboarding.decide(pk, self.outcome)
        return customers().get(pk=pk)


class ApproveView(DecisionView):
    action = "customer.approved"
    outcome = CustomerProfile.Status.APPROVED


class RejectView(DecisionView):
    action = "customer.rejected"
    outcome = CustomerProfile.Status.REJECTED
