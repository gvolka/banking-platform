"""Pytest fixtures shared by the services. Tests run on a real Postgres, never SQLite,
because the ledger rules live in Postgres triggers and row locks."""

import os

import pytest

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret-key-that-is-long-enough")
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


@pytest.fixture
def api():
    from rest_framework.test import APIClient

    return APIClient()
