import json
import uuid

import pytest
from notify import consumer
from notify.models import Notification, ProcessedEvent
from notify.services import handle, send_waiting

pytestmark = pytest.mark.django_db
ALICE, BOB = str(uuid.uuid4()), str(uuid.uuid4())


def event(type, aggregate_id=ALICE, **payload):
    return {
        "event_id": str(uuid.uuid4()),
        "type": type,
        "aggregate_id": aggregate_id,
        "payload": payload,
    }


def journal(amount=123_456):
    def line(customer_id, number, value, text):
        return {
            "customer_id": customer_id,
            "account_number": number,
            "amount_minor": value,
            "currency": "GBP",
            "description": text,
        }

    lines = [
        line(ALICE, "10001111", -amount, "To 10002222"),
        line(BOB, "10002222", amount, "From 10001111"),
        line(None, "10003333", 1, "bank"),
    ]
    return event("JournalPosted", lines=lines)


@pytest.fixture
def contacts():
    handle(event("UserRegistered", ALICE, email="alice@example.com"))
    handle(event("UserRegistered", BOB, email="bob@example.com"))
    Notification.objects.all().delete()


def test_both_sides_of_a_transfer_get_an_email(contacts, mailoutbox):
    handle(journal())
    assert send_waiting() == 2
    assert {(mail.to[0], mail.subject) for mail in mailoutbox} == {
        ("alice@example.com", "£1,234.56 out of account ending 1111"),
        ("bob@example.com", "£1,234.56 in to account ending 2222"),
    }


def test_the_same_event_twice_sends_one_email(contacts, mailoutbox):
    same = journal()
    assert handle(same) is True
    assert handle(same) is False
    send_waiting()
    send_waiting()
    assert len(mailoutbox) == 2


def test_mail_waits_while_the_server_is_down(contacts, mailoutbox, monkeypatch):
    handle(event("UserVerified"))

    def broken(*args, **kwargs):
        raise ConnectionRefusedError

    with monkeypatch.context() as patch:
        patch.setattr("notify.services.send_mail", broken)
        with pytest.raises(OSError):
            send_waiting()
    assert send_waiting() == 1
    assert mailoutbox[0].subject == "You're verified"


def test_events_we_do_not_know_are_ignored():
    assert handle(event("SomethingNew")) is True
    assert not Notification.objects.exists()


class Message:
    def __init__(self, value):
        self._value = value

    def key(self):
        return b"k"

    def headers(self):
        return [("traceparent", b"")]

    def value(self):
        return self._value


class DeadLetters:
    def __init__(self):
        self.saved = []

    def produce(self, topic, key, value, headers):
        self.saved.append((topic, value, headers))

    def flush(self, timeout):
        return 0


@pytest.mark.parametrize("value", [b"not json", json.dumps(event("PaymentFailed")).encode()])
def test_a_poison_event_goes_to_dead_letters(value):
    dead_letters = DeadLetters()
    consumer.process(Message(value), dead_letters, first_wait=0)
    assert [saved[1] for saved in dead_letters.saved] == [value]
    # Nothing half done is left behind, so it can be replayed after a fix
    assert not ProcessedEvent.objects.exists()


def test_a_good_event_is_not_a_dead_letter():
    dead_letters = DeadLetters()
    consumer.process(Message(json.dumps(event("UserVerified")).encode()), dead_letters)
    assert dead_letters.saved == []
    assert Notification.objects.count() == 1
