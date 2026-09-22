import pytest
from django.core.management import CommandError, call_command


def test_the_demo_logins_need_an_explicit_switch(db):
    with pytest.raises(CommandError, match="DEMO"):
        call_command("seed_demo")
