"""What customers can do with their own accounts. The customer id always comes from the token."""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from ledgerly_common.user_auth import IsCustomer, IsVerifiedCustomer
from rest_framework import generics, status
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response

from ledger.internal_views import validated
from ledger.models import Account, Posting
from ledger.serializers import (
    AccountSerializer,
    CreateMyAccountSerializer,
    TransactionSerializer,
)
from ledger.services.accounts import open_customer_account


class MyAccountsMixin:
    def my_accounts(self):
        # An account id that belongs to someone else looks exactly like one that doesn't exist
        customer = Q(customer_id=self.request.user.customer_id)
        return Account.objects.filter(customer).select_related("balance").order_by("created_at")


class MyAccountsView(MyAccountsMixin, generics.ListAPIView):
    serializer_class = AccountSerializer
    pagination_class = None

    def get_permissions(self):
        return [IsVerifiedCustomer() if self.request.method == "POST" else IsCustomer()]

    def get_queryset(self):
        return self.my_accounts()

    @extend_schema(request=CreateMyAccountSerializer, responses={201: AccountSerializer})
    def post(self, request):
        data = validated(CreateMyAccountSerializer, request)
        account = open_customer_account(customer_id=request.user.customer_id, **data)
        return Response(AccountSerializer(account).data, status=status.HTTP_201_CREATED)


class MyAccountView(MyAccountsMixin, generics.RetrieveAPIView):
    permission_classes = [IsCustomer]
    serializer_class = AccountSerializer

    def get_queryset(self):
        return self.my_accounts()


class NewestFirst(CursorPagination):
    """Cursor pages stay correct while new transactions arrive, and stay fast at any depth."""

    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100
    ordering = "-id"


class TransactionsView(MyAccountsMixin, generics.ListAPIView):
    permission_classes = [IsCustomer]
    serializer_class = TransactionSerializer
    pagination_class = NewestFirst
    queryset = Posting.objects.none()

    def get_queryset(self):
        account = get_object_or_404(self.my_accounts(), pk=self.kwargs["pk"])
        return account.postings.select_related("journal")
