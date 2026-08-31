import logging
import signal

from django.core.management.base import BaseCommand
from ledgerly_common.outbox.relay import make_producer

from notify.consumer import make_consumer, process
from notify.services import send_waiting

log = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Read events and email customers about them, and keep going"
    running = True

    def handle(self, *args, **options):
        # Finish the event in hand before stopping
        signal.signal(signal.SIGTERM, self.stop)
        signal.signal(signal.SIGINT, self.stop)
        consumer, dead_letters = make_consumer(), make_producer()
        try:
            while self.running:
                message = consumer.poll(1.0)
                if message is not None and message.error():
                    log.warning("kafka: %s", message.error())
                elif message is not None:
                    process(message, dead_letters)
                    consumer.commit(message, asynchronous=False)
                self.send()
        finally:
            consumer.close()

    def send(self):
        try:
            send_waiting()
        except OSError as error:
            log.warning("mail server: %r", error)

    def stop(self, *_):
        self.running = False
