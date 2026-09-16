from drf_spectacular.utils import extend_schema
from ledgerly_common.audit.api import AdminAction
from ledgerly_common.user_auth import IsAdmin
from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from ledger.models import Account, Reconciliation
from ledger.serializers import AccountSerializer
from ledger.services.accounts import set_frozen
from ledger.services.reconciliation import reconcile


class AccountsView(ListAPIView):
    """One customer's accounts: ?customer_id=..."""

    permission_classes = [IsAdmin]
    serializer_class = AccountSerializer
    pagination_class = None
    queryset = Account.objects.none()

    def get_queryset(self):
        customer_id = serializers.UUIDField().run_validation(
            self.request.query_params.get("customer_id", "")
        )
        accounts = Account.objects.filter(customer_id=customer_id)
        return accounts.select_related("balance").order_by("created_at")


class FreezeView(AdminAction):
    action = "account.frozen"
    result_serializer = AccountSerializer

    def act(self, pk, reason):
        return set_frozen(pk, True)


class UnfreezeView(AdminAction):
    action = "account.unfrozen"
    result_serializer = AccountSerializer

    def act(self, pk, reason):
        return set_frozen(pk, False)


class ReconciliationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reconciliation
        fields = ["id", "ran_at", "ok", "postings_checked", "problems"]


class ReconciliationView(APIView):
    """The latest checks of the books, and a way to run one now."""

    permission_classes = [IsAdmin]

    @extend_schema(responses=ReconciliationSerializer(many=True))
    def get(self, request):
        return Response(ReconciliationSerializer(Reconciliation.objects.all()[:30], many=True).data)

    @extend_schema(request=None, responses=ReconciliationSerializer)
    def post(self, request):
        return Response(ReconciliationSerializer(reconcile()).data)
