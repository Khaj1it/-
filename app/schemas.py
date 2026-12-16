from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, field_validator


class TicketStatus(StrEnum):
    NEW = "NEW"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class TicketCreate(BaseModel):
    requester_id: int = Field(strict=True)
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    description: str
    category: str = Field(max_length=100)


class TicketRead(TicketCreate):
    id: int
    status: TicketStatus = TicketStatus.NEW
    assignee_id: int | None = None
    created_at: AwareDatetime
    resolved_at: AwareDatetime | None = None

    @field_validator("created_at", "resolved_at")
    @classmethod
    def normalize_utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(timezone.utc) if value is not None else None
