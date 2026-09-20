"""Stand-ins for the other services that behave like them, including when they break."""

import uuid

from ledgerly_common.http import Refused, Unavailable


def refused(code, status=409):
    return Refused(status, code, code, {})


class FakeCore:
    def __init__(self):
        self.accounts = {}
        self.balances = {}
        self.holds = {}
        self.journals = {}
        # Names of calls that will fail next. "x:before" fails without doing the work,
        # "x:after" does the work and then loses the answer.
        self.breaks = []

    def open(self, customer_id=None, balance=0, currency="GBP"):
        account = {
            "id": str(uuid.uuid4()),
            "customer_id": str(customer_id or uuid.uuid4()),
            "currency": currency,
            "sort_code": "000000",
            "account_number": f"{10_000_000 + len(self.accounts)}",
            "status": "active",
        }
        self.accounts[account["id"]] = account
        self.balances[account["id"]] = balance
        return account

    def _break(self, name):
        if name in self.breaks:
            self.breaks.remove(name)
            raise Unavailable(name)

    def account(self, account_id):
        self._break("account:before")
        if str(account_id) not in self.accounts:
            raise refused("account_not_found", 404)
        return self.accounts[str(account_id)]

    def find_account(self, sort_code, account_number):
        for account in self.accounts.values():
            if (account["sort_code"], account["account_number"]) == (sort_code, account_number):
                return account
        raise refused("account_not_found", 404)

    def system_account(self, code, currency):
        for account in self.accounts.values():
            if (account["account_number"], account["currency"]) == (code, currency):
                return account | {"ledger_balance": self.balances[account["id"]]}
        account = self.open(currency=currency)
        account["customer_id"], account["account_number"] = None, code
        return self.system_account(code, currency)

    def held(self, account_id):
        return sum(
            hold["amount_minor"]
            for hold in self.holds.values()
            if hold["account_id"] == account_id and hold["status"] == "active"
        )

    def place_hold(self, *, idem_key, account_id, amount_minor, **_):
        self._break("hold:before")
        if idem_key not in self.holds:
            if self.balances[account_id] - self.held(account_id) < amount_minor:
                raise refused("insufficient_funds")
            self.holds[idem_key] = {
                "id": str(uuid.uuid4()),
                "account_id": account_id,
                "amount_minor": amount_minor,
                "status": "active",
            }
        self._break("hold:after")
        return self.holds[idem_key]

    def release_hold(self, hold_id):
        hold = next(hold for hold in self.holds.values() if hold["id"] == str(hold_id))
        hold["status"] = "released"
        return hold

    def post_journal(self, *, idem_key, lines, hold_id=None, **_):
        self._break("post:before")
        if idem_key not in self.journals:
            totals = {}
            for line in lines:
                currency = self.accounts[line["account_id"]]["currency"]
                totals[currency] = totals.get(currency, 0) + line["amount_minor"]
            assert not any(totals.values()), "the lines must balance in each currency"
            for line in lines:
                status = self.accounts[line["account_id"]]["status"]
                if status != "active":
                    raise refused("account_not_active")
            for line in lines:
                self.balances[line["account_id"]] += line["amount_minor"]
            for hold in self.holds.values():
                if hold["id"] == str(hold_id):
                    hold["status"] = "captured"
            self.journals[idem_key] = {"id": str(uuid.uuid4()), "lines": lines}
        self._break("post:after")
        return self.journals[idem_key]

    def reverse_journal(self, journal_id, *, idem_key):
        self._break("reverse:before")
        original = next(j for j in self.journals.values() if j["id"] == str(journal_id))
        lines = [line | {"amount_minor": -line["amount_minor"]} for line in original["lines"]]
        for line in lines:
            if self.balances[line["account_id"]] + line["amount_minor"] < 0:
                raise refused("insufficient_funds")
        return self.post_journal(idem_key=idem_key, lines=lines)


class FakeIdentity:
    def __init__(self):
        self.answer = {"result": "match", "name": ""}

    def match_name(self, customer_id, name):
        if self.answer is None:
            raise Unavailable("identity")
        return self.answer
