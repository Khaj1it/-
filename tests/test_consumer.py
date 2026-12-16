import json
import uuid
from datetime import timezone

import pytest
from sqlalchemy.exc import OperationalError

from app.consumer import handle_message, parse_event


EVENT = {
    "event_id": "94f60527-711f-47ab-b7c7-663c9e5e47be",
    "ticket_id": 42,
    "event_type": "ticket.created",
    "category": "network",
    "status": "NEW",
    "occurred_at": "2026-12-16T12:00:00+09:00",
    "created_at": "2026-12-16T03:00:00Z",
}


def encoded(**changes):
    return json.dumps({**EVENT, **changes}).encode()


def test_parse_event_validates_contract_and_normalizes_utc():
    event = parse_event(encoded(), b"42")
    assert event.event_id == uuid.UUID(EVENT["event_id"])
    assert event.occurred_at == event.created_at
    assert event.occurred_at.tzinfo == timezone.utc


@pytest.mark.parametrize("payload,key", [
    (b"{", b"42"),
    (b"[]", b"42"),
    (encoded(event_id="wrong"), b"42"),
    (encoded(ticket_id=True), b"42"),
    (encoded(ticket_id="42"), b"42"),
    (encoded(occurred_at="2026-12-16T03:00:00"), b"42"),
    (encoded(created_at="wrong"), b"42"),
    (encoded(category=""), b"42"),
    (encoded(), b"43"),
    (json.dumps({key: value for key, value in EVENT.items() if key != "status"}).encode(), b"42"),
])
def test_parse_event_rejects_invalid_messages(payload, key):
    with pytest.raises(ValueError):
        parse_event(payload, key)


class Message:
    def __init__(self, value):
        self._value = value

    def value(self):
        return self._value

    def key(self):
        return b"42"

    def topic(self):
        return "ticket.events.v1"

    def partition(self):
        return 0

    def offset(self):
        return 1


class Consumer:
    def __init__(self, calls):
        self.calls = calls

    def commit(self, *, message, asynchronous):
        assert asynchronous is False
        self.calls.append("offset")
        return []


def test_database_failure_retries_before_offset_commit():
    calls = []

    def save(event):
        calls.append("database")
        if calls.count("database") == 1:
            raise OperationalError("INSERT", {}, Exception("database unavailable"))

    handle_message(Message(encoded()), Consumer(calls), save, retry_delay=0)
    assert calls == ["database", "database", "offset"]


def test_bad_json_is_skipped_and_next_event_is_processed():
    calls = []
    consumer = Consumer(calls)

    def save(event):
        calls.append(event.ticket_id)

    handle_message(Message(b"{"), consumer, save)
    handle_message(Message(encoded()), consumer, save)
    assert calls == ["offset", 42, "offset"]
