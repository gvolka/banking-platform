from django.apps import AppConfig
from django.conf import settings

from ledgerly_common import tracing


class TracingConfig(AppConfig):
    name = "ledgerly_common.tracing"
    label = "tracing"

    def ready(self):
        tracing.start(settings.SERVICE_NAME)
