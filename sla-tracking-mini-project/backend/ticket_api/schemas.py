from datetime import datetime
from enum import StrEnum

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from ticket_api.sla import to_aware_utc


class TicketStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


def _validate_email(value: str) -> str:
    # Minimal dependency-free email validation: requires one "@" with non-empty
    # local and domain parts, and a dot in the domain.
    if " " in value or value.count("@") != 1:
        raise ValueError("value is not a valid email address")
    local, domain = value.split("@")
    if not local or not domain or "." not in domain:
        raise ValueError("value is not a valid email address")
    if domain.startswith(".") or domain.endswith("."):
        raise ValueError("value is not a valid email address")
    return value

class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _validate_email(value)

class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str


class TicketCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=5000)
    priority: TicketPriority = TicketPriority.MEDIUM


class TicketUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    assignee_id: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def ensure_at_least_one_field(self) -> "TicketUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    priority: TicketPriority
    user_id: int
    assignee_id: int | None
    status: TicketStatus
    created_at: datetime
    due_at: datetime

    @field_serializer("created_at", "due_at")
    def serialize_utc_datetime(self, value: datetime) -> str:
        return to_aware_utc(value).isoformat()


class TicketList(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[TicketRead]


class PriorityCounts(BaseModel):
    low: int
    medium: int
    high: int


class SlaDashboard(BaseModel):
    open_count: int
    overdue_count: int
    due_soon_count: int
    open_by_priority: PriorityCounts

class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)

class CommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    body: str


class ProblemDetails(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str
    instance: str
