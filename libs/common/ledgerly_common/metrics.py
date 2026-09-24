"""Numbers for Prometheus at /metrics. The gateway doesn't let anyone outside see them."""

import os
import time

from django.conf import settings
from django.http import HttpResponse
from django.urls import path
from django.utils import timezone
from django.utils.module_loading import import_string
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    REGISTRY,
    CollectorRegistry,
    Histogram,
    generate_latest,
    multiprocess,
)
from prometheus_client.core import GaugeMetricFamily

# Where gunicorn's workers share their numbers, which has to exist before the first one is made
if folder := os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
    os.makedirs(folder, exist_ok=True)

REQUESTS = Histogram(
    "http_request_seconds",
    "How long requests take",
    ["service", "method", "route", "status"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10],
)


class MetricsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.perf_counter()
        response = self.get_response(request)
        # The route and not the path, or every payment id would become its own time series
        route = request.resolver_match.route if request.resolver_match else "unknown"
        if not route.startswith(("health", "metrics")):
            labels = [settings.SERVICE_NAME, request.method, route, response.status_code]
            REQUESTS.labels(*labels).observe(time.perf_counter() - started)
        return response


class DatabaseGauges:
    """Read from the database on each scrape, so they are right whichever process did the work.

    A service lists its own in settings.GAUGES, as functions that yield (name, help, value) or
    (name, help, value, labels).
    """

    def collect(self):
        families = {}
        for source in ["ledgerly_common.metrics.outbox_gauges", *settings.GAUGES]:
            for name, text, value, *labels in import_string(source)():
                labels = {"service": settings.SERVICE_NAME, **(labels[0] if labels else {})}
                if name not in families:
                    families[name] = GaugeMetricFamily(name, text, labels=list(labels))
                families[name].add_metric([str(label) for label in labels.values()], value)
        return families.values()


def outbox_gauges():
    from ledgerly_common.outbox.models import OutboxEvent

    waiting = OutboxEvent.objects.filter(published_at=None).order_by("id")
    oldest = waiting.first()
    age = (timezone.now() - oldest.created_at).total_seconds() if oldest else 0
    yield "ledgerly_outbox_waiting", "Events not published yet", waiting.count()
    yield "ledgerly_outbox_oldest_seconds", "Age of the oldest unpublished event", age


def metrics(request):
    registry = CollectorRegistry()
    if os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
        multiprocess.MultiProcessCollector(registry)  # adds up every gunicorn worker
        body = generate_latest(registry)
    else:
        body = generate_latest(REGISTRY)
    gauges = CollectorRegistry()
    gauges.register(DatabaseGauges())
    return HttpResponse(body + generate_latest(gauges), content_type=CONTENT_TYPE_LATEST)


urlpatterns = [path("metrics", metrics)]
