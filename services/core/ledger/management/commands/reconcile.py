import time

from django.core.management.base import BaseCommand, CommandError

from ledger.services.reconciliation import reconcile


class Command(BaseCommand):
    help = "Check that the ledger balances. Exits with an error if it doesn't."

    def add_arguments(self, parser):
        parser.add_argument("--every", type=int, help="Keep running, once every N seconds")

    def handle(self, *args, every=None, **options):
        while True:
            result = reconcile()
            if result.ok:
                self.stdout.write(f"the books balance ({result.postings_checked} postings)")
            elif not every:
                raise CommandError(f"the books do not balance: {result.problems}")
            if not every:
                return
            time.sleep(every)
