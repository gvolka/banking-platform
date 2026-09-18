"""Calls from one service to another."""

import random
import time

import requests

from ledgerly_common.errors import DomainError
from ledgerly_common.service_auth import service_headers

CONNECT_AND_READ_TIMEOUT = (1, 5)


class Unavailable(Exception):
    """We don't know what happened: it may have worked, it may not. Ask again later."""


class Refused(DomainError):
    """The other service understood and said no. Asking again won't change that."""

    def __init__(self, status_code, code, message, details):
        super().__init__(message, code=code, **details)
        self.status_code = status_code


class ServiceClient:
    def __init__(self, name, base_url, *, attempts=3, first_wait=0.1):
        self.name = name
        self.base_url = base_url
        self.attempts = attempts
        self.first_wait = first_wait
        self.session = requests.Session()

    def get(self, path, **options):
        return self._call("GET", path, **options)

    def post(self, path, body=None, **options):
        """Only post what is safe to repeat: this retries when it can't tell what happened."""
        return self._call("POST", path, json=body or {}, **options)

    def _call(self, method, path, headers=None, **options):
        for attempt in range(self.attempts):
            if attempt:
                # Twice as long each time, and random so that callers don't all return at once
                time.sleep(self.first_wait * 2**attempt * random.uniform(0.5, 1))  # noqa: S311
            try:
                response = self.session.request(
                    method,
                    self.base_url + path,
                    headers=headers or service_headers(self.name),
                    timeout=CONNECT_AND_READ_TIMEOUT,
                    **options,
                )
            except requests.RequestException:
                continue
            if response.status_code < 400:
                return response.json()
            if response.status_code < 500 and response.status_code != 429:
                raise self._refused(response)
        raise Unavailable(f"{self.name} did not answer {method} {path}")

    def _refused(self, response):
        try:
            error = response.json()["error"]
        except (ValueError, KeyError, TypeError):
            error = {}
        return Refused(
            response.status_code,
            error.get("code", "refused"),
            error.get("message", "The request was refused."),
            error.get("details") if isinstance(error.get("details"), dict) else {},
        )
