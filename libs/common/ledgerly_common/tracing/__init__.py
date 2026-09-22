"""Follows one payment through every service, including across Kafka.

Off unless OTEL_EXPORTER_OTLP_ENDPOINT says where to send the traces.
"""

import os

from opentelemetry import propagate, trace

tracer = trace.get_tracer("ledgerly")


def start(service_name):
    if not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.django import DjangoInstrumentor
    from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor
    from opentelemetry.instrumentation.requests import RequestsInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    DjangoInstrumentor().instrument(excluded_urls="health,metrics")
    RequestsInstrumentor().instrument()
    # Statements only, never their parameters, which would put personal details in traces
    PsycopgInstrumentor().instrument(enable_commenter=False)


def current_traceparent():
    """The current trace as text, to save next to an event."""
    carrier = {}
    propagate.inject(carrier)
    return carrier.get("traceparent", "")


def continue_from(traceparent):
    """The context to start a span in, so it joins the trace that caused the event."""
    return propagate.extract({"traceparent": traceparent}) if traceparent else None
