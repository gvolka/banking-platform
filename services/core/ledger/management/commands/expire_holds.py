import time

from django.core.management.base import BaseCommand

from ledger.services.holds import expire_holds


class Command(BaseCommand):
    help = "Release holds that have passed their expiry time"

    def add_arguments(self, parser):
        parser.add_argument("--every", type=int, help="Keep running, once every N seconds")

    def handle(self, *args, every=None, **options):
        while True:
            count = expire_holds()
            if count:
                self.stdout.write(f"released {count} expired holds")
            if not every:
                return
            time.sleep(every)
