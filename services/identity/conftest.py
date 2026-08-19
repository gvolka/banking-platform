import pytest
from ledgerly_common.testing import (  # noqa: F401
    api,
    django_db_modify_db_settings,
    django_db_setup,
    fresh_cache,
    service_api,
)

PASSWORD = "correct-horse-battery"


@pytest.fixture
def alice(db):
    from users.models import User

    return User.objects.create_user("alice@example.com", PASSWORD)


@pytest.fixture
def login(api):  # noqa: F811
    """Log in and return the tokens. Also leaves the api client logged in."""

    def _login(user, password=PASSWORD):
        response = api.post("/v1/auth/login", {"email": user.email, "password": password})
        body = response.json()
        if "access" in body:
            api.credentials(HTTP_AUTHORIZATION=f"Bearer {body['access']}")
        return body

    return _login
