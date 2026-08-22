import time

from django.core.management.base import BaseCommand

from payments.services import idempotency
from payments.services.recovery import resume_payments


class Command(BaseCommand):
    help = "Finish payments that were interrupted, and forget old idempotency keys"

    def add_arguments(self, parser):
        parser.add_argument("--every", type=int, help="Keep running, once every N seconds")

    def handle(self, *args, every=None, **options):
        while True:
            finished = resume_payments()
            if finished:
                self.stdout.write(f"finished {finished} interrupted payments")
            idempotency.purge()
            if not every:
                return
            time.sleep(every)
