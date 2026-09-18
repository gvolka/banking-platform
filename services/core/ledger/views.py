"""What customers can do with their own accounts. The customer id always comes from the token."""

from datetime import datetime, time, timedelta

from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from ledgerly_common.user_auth import IsCustomer, IsVerifiedCustomer
from rest_framework import generics, status
from rest_framework.exceptions import NotFound
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from ledger.internal_views import validated
from ledger.models import Account, Posting
from ledger.serializers import (
    AccountSerializer,
    CreateMyAccountSerializer,
    TransactionFilterSerializer,
    TransactionSerializer,
)
from ledger.services import statements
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
        return self.search(account.postings.select_related("journal"))

    def search(self, postings):
        filters = TransactionFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        wanted = filters.validated_data
        if wanted.get("q"):
            postings = postings.filter(description__icontains=wanted["q"])
        if wanted.get("direction"):
            is_in = wanted["direction"] == "in"
            postings = postings.filter(Q(amount_minor__gt=0) if is_in else Q(amount_minor__lt=0))
        if wanted.get("since"):
            postings = postings.filter(created_at__gte=_midnight(wanted["since"]))
        if wanted.get("until"):
            next_day = wanted["until"] + timedelta(days=1)
            postings = postings.filter(created_at__lt=_midnight(next_day))
        return postings

    @extend_schema(parameters=[TransactionFilterSerializer])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


def _midnight(day):
    return datetime.combine(day, time.min, statements.LONDON)


class StatementView(MyAccountsMixin, APIView):
    permission_classes = [IsCustomer]
    formats = {
        "pdf": ("application/pdf", statements.as_pdf),
        "csv": ("text/csv; charset=utf-8", statements.as_csv),
    }

    @extend_schema(responses={(200, "application/pdf"): bytes, (200, "text/csv"): bytes})
    def get(self, request, pk, year, month, extension):
        account = get_object_or_404(self.my_accounts(), pk=pk)
        if not (1 <= month <= 12 and 2000 <= year <= 9000):
            raise NotFound()
        content_type, render = self.formats[extension]
        name = f"ledgerly-{account.account_number}-{year}-{month:02d}.{extension}"
        return HttpResponse(
            render(statements.build(account, year, month)),
            content_type=content_type,
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )


class ExportView(MyAccountsMixin, APIView):
    """Our part of "export my data". Identity collects it from every service."""

    permission_classes = [IsCustomer]

    @extend_schema(responses=dict)
    def get(self, request):
        accounts = self.my_accounts().prefetch_related("postings__journal")
        return Response(
            {
                "accounts": [
                    AccountSerializer(account).data
                    | {"transactions": TransactionSerializer(account.postings, many=True).data}
                    for account in accounts
                ]
            }
        )
