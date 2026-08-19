import re

import pytest
from conftest import PASSWORD

pytestmark = pytest.mark.django_db
NEW = "a-brand-new-passphrase"


def test_changing_the_password_logs_out_everywhere(api, login, alice):
    refresh = login(alice)["refresh"]
    body = {"current_password": PASSWORD, "new_password": NEW}
    assert api.post("/v1/auth/password/change", body).status_code == 204
    assert api.post("/v1/auth/refresh", {"refresh": refresh}).status_code == 401
    assert "access" in login(alice, NEW)


def test_changing_it_needs_the_current_one_and_a_strong_new_one(api, login, alice):
    login(alice)
    url = "/v1/auth/password/change"
    wrong = api.post(url, {"current_password": "nope", "new_password": NEW})
    weak = api.post(url, {"current_password": PASSWORD, "new_password": "short"})
    assert (wrong.status_code, weak.status_code) == (401, 400)


def test_a_reset_link_works_once(api, login, alice, mailoutbox):
    assert api.post("/v1/auth/password/forgot", {"email": alice.email}).status_code == 202
    uid, token = re.search(r"uid=(\S+)&token=(\S+)", mailoutbox[0].body).groups()
    body = {"uid": uid, "token": token, "new_password": NEW}
    assert api.post("/v1/auth/password/reset", body).status_code == 204
    assert api.post("/v1/auth/password/reset", body).status_code == 400
    assert "access" in login(alice, NEW)


def test_an_unknown_email_gets_the_same_answer(api, db, mailoutbox):
    assert api.post("/v1/auth/password/forgot", {"email": "who@x.com"}).status_code == 202
    assert mailoutbox == []
