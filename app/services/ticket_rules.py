from app.schemas import TicketStatus

_NEXT_STATUS = {
    TicketStatus.NEW: TicketStatus.IN_PROGRESS,
    TicketStatus.IN_PROGRESS: TicketStatus.RESOLVED,
    TicketStatus.RESOLVED: TicketStatus.CLOSED,
}


class InvalidTransition(ValueError):
    """The requested change conflicts with the ticket workflow."""


def validate_transition(
    current: TicketStatus,
    target: TicketStatus,
    *,
    assignee_id: int | None = None,
    assignee_role: str | None = None,
) -> None:
    """The caller supplies the role from the assignee's stored user record."""
    if current not in _NEXT_STATUS or _NEXT_STATUS[current] != target:
        raise InvalidTransition(f"Cannot change status from {current} to {target}")
    if target == TicketStatus.IN_PROGRESS and (
        assignee_id is None or assignee_role != "agent"
    ):
        raise InvalidTransition("Starting work requires an assigned agent")
