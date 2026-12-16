from datetime import timedelta

import pytest
from pydantic import ValidationError

from app.schemas import TicketCreate, TicketRead, TicketStatus
from app.services.ticket_rules import InvalidTransition, validate_transition

FIELDS = {"requester_id": 1, "description": "No connection", "category": "network"}


def test_blank_title():
    with pytest.raises(ValidationError) as error:
        TicketCreate(**FIELDS, title="  \t ")
    assert error.value.errors()[0]["loc"] == ("title",)


def test_ticket_accepts_maximum_lengths():
    ticket = TicketCreate(**{**FIELDS, "title": "x" * 255, "category": "y" * 100})
    assert len(ticket.title) == 255
    assert len(ticket.category) == 100


@pytest.mark.parametrize("field,length", [("title", 256), ("category", 101)])
def test_ticket_rejects_excess_length(field, length):
    data = {**FIELDS, "title": "Wi-Fi", field: "x" * length}
    with pytest.raises(ValidationError) as error:
        TicketCreate(**data)
    assert error.value.errors()[0]["loc"] == (field,)
    assert error.value.errors()[0]["type"] == "string_too_long"


def test_new_ticket_defaults_and_utc():
    ticket = TicketRead(**FIELDS, title=" Wi-Fi ", id=42, created_at="2026-12-01T10:00:00+10:00")
    assert ticket.title == "Wi-Fi"
    assert ticket.status == TicketStatus.NEW
    assert ticket.assignee_id is None and ticket.resolved_at is None
    assert ticket.created_at.utcoffset() == timedelta(0)
    assert ticket.created_at.hour == 0


@pytest.mark.parametrize(
    "current,target",
    [
        (TicketStatus.NEW, TicketStatus.CLOSED),
        (TicketStatus.IN_PROGRESS, TicketStatus.NEW),
        (TicketStatus.CLOSED, TicketStatus.IN_PROGRESS),
        (TicketStatus.RESOLVED, TicketStatus.RESOLVED),
    ],
)
def test_invalid_transition(current, target):
    with pytest.raises(InvalidTransition):
        validate_transition(current, target, assignee_id=2, assignee_role="agent")


@pytest.mark.parametrize("user_id,role", [(None, None), (None, "agent"), (1, "requester")])
def test_start_requires_agent(user_id, role):
    with pytest.raises(InvalidTransition):
        validate_transition(
            TicketStatus.NEW, TicketStatus.IN_PROGRESS,
            assignee_id=user_id, assignee_role=role,
        )


def test_ticket_lifecycle():
    validate_transition(
        TicketStatus.NEW, TicketStatus.IN_PROGRESS,
        assignee_id=2, assignee_role="agent",
    )
    validate_transition(TicketStatus.IN_PROGRESS, TicketStatus.RESOLVED)
    validate_transition(TicketStatus.RESOLVED, TicketStatus.CLOSED)
