from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel


class ChatMessageView(BaseModel):
    id: int
    role: str
    content: str
    citations: list[dict[str, Any]]
    is_grounded: bool | None = None
    created_at: datetime


class ConversationSummary(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationView(ConversationSummary):
    messages: list[ChatMessageView]


class ChatStreamEvent(BaseModel):
    """One server-sent event of a streamed reply: text pieces, then the stored conversation."""

    event: Literal["token", "done"]
    text: str | None = None
    conversation: ConversationView | None = None
