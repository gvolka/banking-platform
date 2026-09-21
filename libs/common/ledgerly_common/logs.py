"""One JSON object per line, with a trace id to follow, and with personal details masked."""

import json
import logging
import re
import time

from opentelemetry import trace

log = logging.getLogger("ledgerly.request")

MASKS = [
    # alice@example.com -> a***@example.com
    (re.compile(r"\b([\w.+-])[\w.+-]*@([\w-]+\.[\w.-]+)"), r"\1***@\2"),
    # Tokens of any kind
    (re.compile(r"\beyJ[\w-]+\.[\w-]+\.[\w-]*"), "[token]"),
    # An account number (8 digits) or a card number (13 to 19) -> its last four
    (re.compile(r"(?<![\w-])(?:\d{4}|\d{9,15})(\d{4})(?![\w-])"), r"****\1"),
]


def mask(text):
    for pattern, replacement in MASKS:
        text = pattern.sub(replacement, text)
    return text


class JsonFormatter(logging.Formatter):
    def format(self, record):
        line = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": mask(record.getMessage()),
        }
        span = trace.get_current_span().get_span_context()
        if span.is_valid:
            line["trace_id"] = f"{span.trace_id:032x}"
        line |= getattr(record, "extra_fields", {})
        if record.exc_info:
            line["exception"] = mask(self.formatException(record.exc_info))
        return json.dumps(line, default=str)


class RequestLogMiddleware:
    """Who asked for what, and how it went. Never bodies or query strings: those hold secrets."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.perf_counter()
        response = self.get_response(request)
        if not request.path.startswith(("/health", "/metrics")):
            fields = {
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
                "ms": round((time.perf_counter() - started) * 1000, 1),
                "request_id": request.headers.get("X-Request-ID", ""),
                "user_id": _user_id(response),
            }
            log.info("request", extra={"extra_fields": fields})
        return response


def _user_id(response):
    # DRF works out who is calling, so ask the view and not Django's own request
    context = getattr(response, "renderer_context", None) or {}
    user = getattr(context.get("request"), "_user", None)
    return str(getattr(user, "id", None) or getattr(user, "name", "") or "")
