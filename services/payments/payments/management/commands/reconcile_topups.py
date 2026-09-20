import time

from django.core.management.base import BaseCommand, CommandError

from payments.services.reconciliation import compare_topups


class Command(BaseCommand):
    help = "Check that our top-ups match the card provider and the ledger"

    def add_arguments(self, parser):
        parser.add_argument("--every", type=int, help="Keep running, once every N seconds")

    def handle(self, *args, every=None, **options):
        while True:
            problems = compare_topups()
            if problems and not every:
                raise CommandError("; ".join(problems))
            self.stdout.write(f"{len(problems)} problems" if problems else "top-ups match")
            if not every:
                return
            time.sleep(every)
