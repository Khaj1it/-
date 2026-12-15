"""Run with TEST_DATABASE_URL pointing to a disposable PostgreSQL database."""
import os
import uuid
from datetime import datetime, timezone

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.db.models import Ticket, TicketEvent, User
from app.db.tickets import UnknownRequesterError, create_ticket, get_ticket
from scripts.seed_users import seed_users


@pytest.fixture(scope="module")
def engine():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a disposable PostgreSQL database")
    db = create_engine(url)
    if not db.url.drivername.startswith("postgresql") or db.url.database in {"support", "airflow", "postgres"}:
        pytest.fail("TEST_DATABASE_URL must target a separate PostgreSQL test database")
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = url
    try:
        config = Config("alembic.ini")
        command.upgrade(config, "head")
        command.upgrade(config, "head")
        yield db
    finally:
        if previous is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous
        db.dispose()


def test_create_read_and_reject_unknown_requester(engine):
    with Session(engine) as session, session.begin():
        seed_users(session)
        seed_users(session)
        requester = session.scalar(select(User).where(User.name == "demo_requester"))
        assert requester is not None
        ticket = create_ticket(session, requester_id=requester.id, title="Test", description="Example", category="network")
        ticket_id = ticket.id
        assert ticket.status == "NEW"
        assert ticket.assignee_id is None
        assert ticket.resolved_at is None
        assert ticket.created_at is not None
        with pytest.raises(UnknownRequesterError):
            create_ticket(session, requester_id=-1, title="Missing", description="Example", category="network")
    with Session(engine) as session, session.begin():
        loaded = get_ticket(session, ticket_id)
        assert loaded is not None
        assert loaded.title == "Test"
        event = TicketEvent(event_id=uuid.uuid4(), ticket_id=ticket_id, event_type="ticket.created", category="network", status="NEW", occurred_at=datetime.now(timezone.utc), created_at=loaded.created_at)
        session.add(event)
        session.delete(loaded)
    with Session(engine) as session:
        assert get_ticket(session, ticket_id) is None
        assert session.scalar(select(TicketEvent).where(TicketEvent.ticket_id == ticket_id)) is not None
        assert session.scalar(text("SELECT count(*) FROM users WHERE name = 'demo_requester'")) == 1
