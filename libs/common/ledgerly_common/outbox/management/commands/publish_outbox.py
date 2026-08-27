import time

from django.core.management.base import BaseCommand

from ledgerly_common.outbox.relay import make_producer, publish_batch, purge


class Command(BaseCommand):
    help = "Publish saved events to Kafka, and keep going"

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Publish one batch and stop")

    def handle(self, *args, once=False, **options):
        producer, rounds = make_producer(), 0
        while True:
            count = publish_batch(producer)
            if once:
                return
            rounds += 1
            if rounds % 1000 == 0:
                purge()
            if not count:
                time.sleep(0.5)
