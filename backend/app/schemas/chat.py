"""AI assistant schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=255)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class ChatMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("content must not be blank")
        return stripped


class ChatSource(BaseModel):
    resource_id: int | None = None
    title: str
    resource_type: str | None = None
    source_name: str | None = None
    provenance_status: str | None = None
    website: str | None = None
    booking_url: str | None = None
    score: float | None = None
    why: str | None = None


class ChatMessageRead(BaseModel):
    id: int
    role: str
    content: str
    sources: list[ChatSource] = Field(default_factory=list)
    created_at: datetime


class ConversationSummary(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ConversationRead(ConversationSummary):
    messages: list[ChatMessageRead] = Field(default_factory=list)


class ConversationListResponse(BaseModel):
    count: int
    items: list[ConversationSummary]


class ChatReply(BaseModel):
    conversation_id: int
    provider: str
    urgency: str
    emergency_warning: str | None = None
    disclaimer: str
    message: ChatMessageRead
    sources: list[ChatSource] = Field(default_factory=list)
