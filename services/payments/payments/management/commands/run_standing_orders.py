import time

from django.core.management.base import BaseCommand

from payments.services.standing_orders import run_due


class Command(BaseCommand):
    help = "Make the standing order payments that are due today"

    def add_arguments(self, parser):
        parser.add_argument("--every", type=int, help="Keep running, once every N seconds")

    def handle(self, *args, every=None, **options):
        while True:
            started = run_due()
            if started:
                self.stdout.write(f"started {started} standing order payments")
            if not every:
                return
            time.sleep(every)
