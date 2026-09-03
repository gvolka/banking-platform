from ledgerly_common.audit.api import AdminAction
from ledgerly_common.user_auth import IsAdmin
from rest_framework import serializers
from rest_framework.generics import ListAPIView

from ledger.models import Account
from ledger.serializers import AccountSerializer
from ledger.services.accounts import set_frozen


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
