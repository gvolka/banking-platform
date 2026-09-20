from django.conf import settings
from ledgerly_common.http import ServiceClient


class CoreClient(ServiceClient):
    """Core banking keeps the money. Every call that changes something carries an idem_key,
    so repeating it after a timeout can't move money twice."""

    def account(self, account_id):
        return self.get(f"/internal/accounts/{account_id}")

    def find_account(self, sort_code, account_number):
        return self.get(f"/internal/accounts/by-number/{sort_code}/{account_number}")

    def system_account(self, code, currency):
        return self.post("/internal/accounts/system", {"code": code, "currency": currency})

    def place_hold(self, **body):
        return self.post("/internal/holds", body)

    def release_hold(self, hold_id):
        return self.post(f"/internal/holds/{hold_id}/release")

    def post_journal(self, **body):
        return self.post("/internal/journals", body)

    def reverse_journal(self, journal_id, **body):
        return self.post(f"/internal/journals/{journal_id}/reverse", body)


class IdentityClient(ServiceClient):
    def match_name(self, customer_id, name):
        return self.post(f"/internal/customers/{customer_id}/name-match", {"name": name})


core = CoreClient("core", settings.CORE_URL)
identity = IdentityClient("identity", settings.IDENTITY_URL)
