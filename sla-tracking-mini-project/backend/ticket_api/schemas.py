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


class TicketCategory(StrEnum):
    HARDWARE = "hardware"
    SOFTWARE = "software"
    NETWORK = "network"
    ACCESS = "access"
    HR = "hr"
    FACILITIES = "facilities"
    FINANCE = "finance"
    OTHER = "other"


class ChatRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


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
    category: TicketCategory = TicketCategory.OTHER
    suggestion_id: int | None = Field(default=None, ge=1)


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
    category: TicketCategory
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


class TicketSuggestRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=5000)

    @field_validator("title", "description")
    @classmethod
    def reject_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value must not be blank")
        return value


class TicketSuggestion(BaseModel):
    """Structured output returned by Gemini for category/priority suggestions."""

    category: TicketCategory
    priority: TicketPriority


class TicketSuggestionRead(BaseModel):
    suggestion_id: int
    category: TicketCategory
    priority: TicketPriority
    model: str


class ChatMessage(BaseModel):
    role: ChatRole
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def validate_conversation(self) -> "ChatRequest":
        if self.messages[0].role != ChatRole.USER:
            raise ValueError("the conversation must start with a user message")

        if self.messages[-1].role != ChatRole.USER:
            raise ValueError("the conversation must end with a user message")

        for index, message in enumerate(self.messages):
            expected = ChatRole.USER if index % 2 == 0 else ChatRole.ASSISTANT
            if message.role != expected:
                raise ValueError(
                    "messages must alternate between user and assistant"
                )
            if not message.content.strip():
                raise ValueError("message content must not be blank")

        return self


class ProblemDetails(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str
    instance: str
