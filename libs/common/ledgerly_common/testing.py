"""Pytest fixtures shared by the services. Tests run on a real Postgres, never SQLite,
because the ledger rules live in Postgres triggers and row locks."""

import os
import time
import uuid

import jwt
import pytest
from cryptography.fernet import Fernet

from ledgerly_common.devkeys import make_key_pair

# File settings take precedence over the temporary keys used by the test signer.
os.environ.pop("JWT_PRIVATE_KEY_FILE", None)
os.environ.pop("JWT_PUBLIC_KEY_FILE", None)
PRIVATE_KEY, PUBLIC_KEY = make_key_pair()
os.environ["JWT_PRIVATE_KEY"], os.environ["JWT_PUBLIC_KEY"] = PRIVATE_KEY, PUBLIC_KEY
os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret-key-that-is-long-enough")
os.environ.setdefault("INTERNAL_SERVICE_SECRET", "test-only-internal-secret-long-enough")
os.environ.setdefault("FIELD_ENCRYPTION_KEYS", Fernet.generate_key().decode())
os.environ.setdefault("STRIPE_WEBHOOK_SECRET", "whsec_test")
os.environ.setdefault("DATABASE_URL", "postgres://test:test@localhost:5432/test")


@pytest.fixture(scope="session")
def django_db_modify_db_settings():
    if os.environ.get("TEST_USE_DATABASE_URL"):
        yield
        return

    from django.db import connections
    from testcontainers.community.postgres import PostgresContainer

    with PostgresContainer("postgres:17-alpine", driver=None) as postgres:
        settings = connections["default"].settings_dict
        settings.update(
            HOST=postgres.get_container_host_ip(),
            PORT=postgres.get_exposed_port(5432),
            USER=postgres.username,
            PASSWORD=postgres.password,
            NAME=postgres.dbname,
        )
        yield


@pytest.fixture(autouse=True)
def fresh_cache():
    """Rate limits are counted in the cache, so don't let one test use up another's."""
    from django.core.cache import cache

    cache.clear()


@pytest.fixture
def api():
    from rest_framework.test import APIClient

    return APIClient()


def access_token(customer_id, *, role="customer", kyc="approved", mfa=False, mfa_at=None):
    """A token exactly like the ones Identity makes."""
    now = int(time.time())
    claims = {
        "token_type": "access",
        "jti": uuid.uuid4().hex,
        "sub": str(customer_id),
        "iss": "ledgerly-identity",
        "aud": "ledgerly",
        "iat": now,
        "exp": now + 900,
        "role": role,
        "kyc": kyc,
        "mfa": mfa,
    }
    if mfa_at:
        claims["mfa_at"] = int(mfa_at)
    return jwt.encode(claims, PRIVATE_KEY, algorithm="RS256")


@pytest.fixture
def api_as():
    """api_as(customer_id) is a client logged in as that customer."""
    from rest_framework.test import APIClient

    def _api_as(customer_id, **claims):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token(customer_id, **claims)}")
        return client

    return _api_as


@pytest.fixture
def service_api(settings):
    """A client that calls this service the way another Ledgerly service would."""
    from rest_framework.test import APIClient

    from ledgerly_common.service_auth import service_headers

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=service_headers(settings.SERVICE_NAME)["Authorization"])
    return client


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """Transactional tests clean up with TRUNCATE, which append-only tables refuse.
    Switch off only that guard; UPDATE and DELETE stay blocked in tests too."""
    from django.db import connection

    with django_db_blocker.unblock(), connection.cursor() as cursor:
        cursor.execute(
            "SELECT tgrelid::regclass::text, tgname FROM pg_trigger WHERE tgname LIKE %s",
            [r"%\_no\_truncate"],
        )
        for table, trigger in cursor.fetchall():
            cursor.execute(f"ALTER TABLE {table} DISABLE TRIGGER {trigger}")
