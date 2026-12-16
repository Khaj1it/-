"""Persist Kafka ticket events before acknowledging their offsets."""

import json
import logging
import os
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from confluent_kafka import Consumer
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine

from app.db.models import TicketEvent
from app.db.session import make_engine

LOG = logging.getLogger(__name__)
TOPIC = "ticket.events.v1"
REQUIRED_FIELDS = (
    "event_id", "ticket_id", "event_type", "category", "status", "occurred_at", "created_at"
)


@dataclass(frozen=True)
class Event:
    event_id: uuid.UUID
    ticket_id: int
    event_type: str
    category: str
    status: str
    occurred_at: datetime
    created_at: datetime


def _timestamp(value: object, field: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO 8601 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO 8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def _string(data: dict, field: str, limit: int) -> str:
    value = data[field]
    if not isinstance(value, str) or not value or len(value) > limit:
        raise ValueError(f"{field} must be a nonempty string of at most {limit} characters")
    return value


def parse_event(payload: bytes, key: bytes | None = None) -> Event:
    try:
        data = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError) as exc:
        raise ValueError("event must be UTF-8 JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("event must be a JSON object")
    missing = set(REQUIRED_FIELDS) - data.keys()
    if missing:
        raise ValueError(f"missing fields: {', '.join(sorted(missing))}")
    if not isinstance(data["event_id"], str):
        raise ValueError("event_id must be a UUID string")
    try:
        event_id = uuid.UUID(data["event_id"])
    except ValueError as exc:
        raise ValueError("event_id must be a UUID string") from exc
    ticket_id = data["ticket_id"]
    if isinstance(ticket_id, bool) or not isinstance(ticket_id, int) or ticket_id < 1:
        raise ValueError("ticket_id must be a positive integer")
    if key is not None and key != str(ticket_id).encode("ascii"):
        raise ValueError("Kafka key must equal ticket_id")
    return Event(
        event_id=event_id,
        ticket_id=ticket_id,
        event_type=_string(data, "event_type", 50),
        category=_string(data, "category", 100),
        status=_string(data, "status", 20),
        occurred_at=_timestamp(data["occurred_at"], "occurred_at"),
        created_at=_timestamp(data["created_at"], "created_at"),
    )


def store_event(engine: Engine, event: Event) -> None:
    statement = insert(TicketEvent).values(**vars(event)).on_conflict_do_nothing(
        index_elements=[TicketEvent.event_id]
    )
    with engine.begin() as connection:
        connection.execute(statement)


def handle_message(message, consumer: Consumer, save: Callable[[Event], None], retry_delay: float = 5) -> None:
    try:
        event = parse_event(message.value(), message.key())
    except ValueError as exc:
        LOG.warning("Skipping malformed event at %s[%s] offset %s: %s",
                    message.topic(), message.partition(), message.offset(), exc)
    else:
        while True:
            try:
                save(event)
                break
            except SQLAlchemyError:
                LOG.exception("Database write failed for event %s; retrying", event.event_id)
                time.sleep(retry_delay)
    # A synchronous commit follows the database transaction. If it fails, the
    # process restarts and the event can safely be inserted again.
    offsets = consumer.commit(message=message, asynchronous=False)
    if offsets and any(partition.error for partition in offsets):
        raise RuntimeError(f"Kafka offset commit failed: {offsets}")


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    engine = make_engine()
    consumer = Consumer({
        "bootstrap.servers": os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092"),
        "group.id": "ticket-event-writer-v1",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
        "enable.auto.offset.store": False,
    })
    try:
        consumer.subscribe([TOPIC])
        LOG.info("Listening for %s", TOPIC)
        while True:
            message = consumer.poll(1.0)
            if message is None:
                continue
            if message.error():
                LOG.error("Kafka consumer error: %s", message.error())
                continue
            handle_message(message, consumer, lambda event: store_event(engine, event))
    finally:
        consumer.close()
        engine.dispose()


if __name__ == "__main__":
    main()
