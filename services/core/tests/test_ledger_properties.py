"""Throw random sequences of money movements at the ledger, then check what must always hold."""

from django.db import connection
from django.db.models import Sum
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra.django import TestCase
from ledger.models import AccountBalance, Currency, JournalEntry, Posting
from ledger.services.accounts import system_account
from ledger.services.journal import Line, post_journal, reverse_journal
from ledgerly_common.errors import DomainError

from tests.helpers import customer_account

account = st.integers(0, 5)
amount = st.integers(-50_000, 50_000)
steps = st.lists(
    st.one_of(
        st.tuples(st.just("deposit"), account, st.integers(1, 100_000)),
        st.tuples(st.just("transfer"), account, account, st.integers(1, 100_000)),
        # Mostly nonsense: any accounts, any amounts, usually unbalanced
        st.tuples(st.just("raw"), st.lists(st.tuples(account, amount), max_size=5)),
        st.tuples(st.just("replay"), st.integers(0, 30)),
        st.tuples(st.just("reverse"), st.integers(0, 30)),
    ),
    max_size=30,
)


class LedgerProperties(TestCase):
    @settings(max_examples=60, deadline=None)
    @given(steps)
    def test_money_is_never_created_or_lost(self, steps):
        accounts = [customer_account(currency) for currency in Currency.values for _ in range(2)]
        requests = []

        for number, (kind, *args) in enumerate(steps):
            try:
                if kind == "replay":
                    if requests:
                        before = Posting.objects.count()
                        post_journal(**requests[args[0] % len(requests)])
                        assert Posting.objects.count() == before
                elif kind == "reverse":
                    entries = list(JournalEntry.objects.order_by("posted_at", "id"))
                    if entries:
                        entry = entries[args[0] % len(entries)]
                        reverse_journal(entry=entry, idem_key=f"reverse-{number}")
                else:
                    request = {
                        "idem_key": f"step-{number}",
                        "type": "adjustment",
                        "lines": self.lines(kind, args, accounts),
                    }
                    post_journal(**request)
                    requests.append(request)
            except DomainError:
                pass  # refusing a request is fine, breaking an invariant is not

        self.check_invariants()

    def lines(self, kind, args, accounts):
        if kind == "deposit":
            target = accounts[args[0]]
            bank = system_account("suspense", target.currency)
            return [Line(bank.id, -args[1]), Line(target.id, args[1])]
        if kind == "transfer":
            source, destination, value = args
            return [Line(accounts[source].id, -value), Line(accounts[destination].id, value)]
        return [Line(accounts[index].id, value) for index, value in args[0]]

    def check_invariants(self):
        for total in Posting.objects.values("currency").annotate(total=Sum("amount_minor")):
            assert total["total"] == 0

        for balance in AccountBalance.objects.select_related("account"):
            postings = balance.account.postings.aggregate(total=Sum("amount_minor"))["total"] or 0
            assert balance.ledger_minor == postings
            assert balance.allow_negative or balance.ledger_minor >= 0

        # The database's own deferred checks agree
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
