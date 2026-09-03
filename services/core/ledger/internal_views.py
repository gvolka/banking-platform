"""Endpoints for the other services. Core is the only one that may change a balance,
so everything that moves money comes through here."""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from ledgerly_common.service_auth import InternalAPI
from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from ledger.models import SORT_CODE, Account, Hold, JournalEntry
from ledger.serializers import (
    AccountSerializer,
    HoldSerializer,
    JournalSerializer,
    OpenAccountSerializer,
    PlaceHoldSerializer,
    PostJournalSerializer,
    ReverseJournalSerializer,
    SystemAccountSerializer,
)
from ledger.services.accounts import open_account, system_account
from ledger.services.holds import place_hold, release_hold
from ledger.services.journal import Line, post_journal, reverse_journal


def validated(serializer_class, request):
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def journal_response(entry, created):
    code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return Response(JournalSerializer(entry).data, status=code)


class AccountsView(InternalAPI, APIView):
    @extend_schema(request=OpenAccountSerializer, responses={201: AccountSerializer})
    def post(self, request):
        account = open_account(**validated(OpenAccountSerializer, request))
        return Response(AccountSerializer(account).data, status=status.HTTP_201_CREATED)


class AccountView(InternalAPI, RetrieveAPIView):
    queryset = Account.objects.select_related("balance")
    serializer_class = AccountSerializer


class SystemAccountView(InternalAPI, APIView):
    """The bank's own account for a purpose, such as card clearing."""

    @extend_schema(request=SystemAccountSerializer, responses=AccountSerializer)
    def post(self, request):
        account = system_account(**validated(SystemAccountSerializer, request))
        return Response(AccountSerializer(account).data)


class HoldsView(InternalAPI, APIView):
    @extend_schema(request=PlaceHoldSerializer, responses={201: HoldSerializer})
    def post(self, request):
        hold, created = place_hold(**validated(PlaceHoldSerializer, request))
        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(HoldSerializer(hold).data, status=code)


class ReleaseHoldView(InternalAPI, APIView):
    @extend_schema(request=None, responses=HoldSerializer)
    def post(self, request, pk):
        hold = release_hold(get_object_or_404(Hold, pk=pk))
        return Response(HoldSerializer(hold).data)


class JournalsView(InternalAPI, APIView):
    @extend_schema(request=PostJournalSerializer, responses={201: JournalSerializer})
    def post(self, request):
        data = validated(PostJournalSerializer, request)
        lines = [Line(**line) for line in data.pop("lines")]
        return journal_response(*post_journal(lines=lines, **data))


class JournalView(InternalAPI, RetrieveAPIView):
    queryset = JournalEntry.objects.prefetch_related("postings")
    serializer_class = JournalSerializer


class ReverseJournalView(InternalAPI, APIView):
    @extend_schema(request=ReverseJournalSerializer, responses={201: JournalSerializer})
    def post(self, request, pk):
        entry = get_object_or_404(JournalEntry, pk=pk)
        data = validated(ReverseJournalSerializer, request)
        return journal_response(*reverse_journal(entry=entry, **data))


class FindAccountView(InternalAPI, APIView):
    """Look an account up by the numbers people share. Only ever finds customer accounts."""

    @extend_schema(responses=AccountSerializer)
    def get(self, request, sort_code, account_number):
        account = get_object_or_404(
            Account.objects.select_related("balance").exclude(status=Account.Status.CLOSED),
            kind=Account.Kind.CUSTOMER,
            account_number=account_number if sort_code == SORT_CODE else "",
        )
        return Response(AccountSerializer(account).data)
