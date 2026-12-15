from sqlalchemy.orm import Session

from app.db.models import Ticket, User


class UnknownRequesterError(ValueError):
    pass


def create_ticket(session: Session, *, requester_id: int, title: str, description: str, category: str) -> Ticket:
    """Persist one new ticket in the caller's transaction."""
    requester = session.get(User, requester_id)
    if requester is None or requester.role != "requester":
        raise UnknownRequesterError(f"Unknown requester_id: {requester_id}")
    ticket = Ticket(requester_id=requester_id, title=title, description=description, category=category)
    session.add(ticket)
    session.flush()
    session.refresh(ticket)
    return ticket


def get_ticket(session: Session, ticket_id: int) -> Ticket | None:
    return session.get(Ticket, ticket_id)
