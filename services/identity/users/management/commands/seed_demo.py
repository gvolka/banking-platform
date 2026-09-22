"""Fills an empty sandbox with people to log in as, through the same API everyone uses."""

import time
import uuid

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from users.models import User

PASSWORD = "ledgerly-demo-2027"  # noqa: S105
ADMIN = "admin@ledgerly.test"
# Fixed so a demo can be repeated. "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP" in an authenticator app.
ADMIN_TOTP_KEY = "48656c6c6f21deadbeef48656c6c6f21deadbeef"


class Command(BaseCommand):
    help = "Create demo customers and an admin. Refuses to run unless DEMO=true."

    def add_arguments(self, parser):
        parser.add_argument("--code", action="store_true", help="Print the admin's current code")

    def handle(self, *args, code=False, **options):
        if not settings.DEMO:
            raise CommandError("This creates logins with a public password. Set DEMO=true first.")
        if code:
            self.stdout.write(f"{TOTP(bytes.fromhex(ADMIN_TOTP_KEY)).token():06d}")
            return
        if User.objects.filter(email=ADMIN).exists():
            self.stdout.write("the demo data is already there")
            return

        alice, bob = Person("alice", "Alice Morgan"), Person("bob", "Bob Okafor")
        Person("rita", "Rita Review")
        alice.main = alice.open("Current account", "GBP")
        alice.open("Holiday money", "EUR")
        savings = alice.open("Rainy day", "GBP")
        bob.main = bob.open("Current account", "GBP")
        alice.top_up(1_850_00)
        bob.top_up(420_00)
        payee = alice.add_payee(bob)
        alice.pay(24_50, "Pizza night", payee_id=payee)
        alice.pay(12_00, "Cinema", payee_id=payee)
        alice.pay(200_00, "", destination_account_id=savings)
        bob.pay(8_75, "Coffee", payee_id=bob.add_payee(alice))

        # Last, because finding it means the rest is finished
        with transaction.atomic():
            admin = User.objects.create_user(ADMIN, PASSWORD, role=User.Role.ADMIN)
            TOTPDevice.objects.create(user=admin, name="demo", key=ADMIN_TOTP_KEY)
        self.stdout.write("created alice, bob, rita and an admin")


class Person:
    def __init__(self, first, full_name):
        self.name = full_name
        login = {"email": f"{first}@ledgerly.test", "password": PASSWORD}
        self.token = None
        requests.post(self.url("identity", "auth/signup"), json=login, timeout=30)
        self.token = self.call("identity", "auth/login", login)["access"]
        details = {
            "full_name": full_name,
            "date_of_birth": "1994-03-12",
            "address": "12 Sample Street, London E1 6AN",
        }
        requests.post(
            self.url("identity", "me/kyc"), json=details, headers=self.headers(), timeout=30
        )
        # The new token knows about the identity check
        self.token = self.call("identity", "auth/login", login)["access"]

    def url(self, service, path):
        return f"{settings.GATEWAY_URL}/api/{service}/v1/{path}"

    def headers(self):
        auth = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        return auth | {"Idempotency-Key": str(uuid.uuid4())}

    def call(self, service, path, body):
        response = requests.post(
            self.url(service, path), json=body, headers=self.headers(), timeout=30
        )
        if not response.ok:
            raise CommandError(f"{path}: {response.status_code} {response.text}")
        return response.json()

    def open(self, name, currency):
        return self.call("core", "accounts", {"name": name, "currency": currency})

    def top_up(self, amount_minor):
        body = {"account_id": self.main["id"], "amount_minor": amount_minor}
        topup = self.call("payments", "topups", body)
        for _ in range(60):
            url = self.url("payments", f"topups/{topup['id']}")
            if requests.get(url, headers=self.headers(), timeout=30).json()["status"] != "pending":
                return
            time.sleep(0.5)
        raise CommandError("the top-up never arrived")

    def add_payee(self, person):
        body = {"name": person.name} | {
            field: person.main[field] for field in ("sort_code", "account_number")
        }
        return self.call("payments", "payees", body)["id"]

    def pay(self, amount_minor, reference, **destination):
        if "destination_account_id" in destination:
            destination["destination_account_id"] = destination["destination_account_id"]["id"]
        body = {"source_account_id": self.main["id"], "amount_minor": amount_minor}
        self.call("payments", "transfers", body | {"reference": reference} | destination)
