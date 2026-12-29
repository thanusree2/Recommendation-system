"""Conversation persistence + retrieval-augmented replies."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ai.rag import RagService
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.database.base import utcnow
from app.models.chat import Conversation, Message
from app.schemas.chat import ChatMessageRead, ChatSource
from app.services.audit_service import record_audit
from app.services.resource_service import ResourceService
from app.services.safety_service import AssessmentResult, assess_symptoms


class ChatService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.resources = ResourceService(db)
        self.rag = RagService()
        self.settings = get_settings()

    # ---------------------------------------------------------- conversations
    def create_conversation(self, user_id: int, title: str | None) -> Conversation:
        conversation = Conversation(
            user_id=user_id, title=title or "New conversation"
        )
        self.db.add(conversation)
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def list_conversations(self, user_id: int) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_conversation(self, user_id: int, conversation_id: int) -> Conversation:
        stmt = (
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
        conversation = self.db.execute(stmt).scalar_one_or_none()
        if conversation is None:
            raise NotFoundError("Conversation not found")
        return conversation

    def delete_conversation(self, user_id: int, conversation_id: int) -> None:
        conversation = self.get_conversation(user_id, conversation_id)
        self.db.delete(conversation)
        self.db.commit()
        record_audit(
            self.db,
            action="chat.deleted",
            user_id=user_id,
            entity="conversation",
            entity_id=conversation_id,
        )

    # --------------------------------------------------------------- messages
    def reply(
        self, *, user_id: int, conversation_id: int, content: str
    ) -> tuple[Conversation, Message, AssessmentResult, str]:
        conversation = self.get_conversation(user_id, conversation_id)

        self.db.add(
            Message(conversation_id=conversation.id, role="user", content=content)
        )
        if conversation.title == "New conversation":
            conversation.title = content[:60]

        safety = assess_symptoms(content)
        recommendation = self.resources.recommend(
            user_id=None,
            query_text=content,
            top_k=4,
            backend=self.settings.engine_default_backend,
        )
        items: list[dict[str, Any]] = recommendation["items"]

        answer, provider_name = self.rag.answer(
            question=content, items=items, safety=safety
        )
        sources = [
            {
                "resource_id": item.get("resource_id"),
                "title": item.get("title") or "Untitled resource",
                "resource_type": item.get("resource_type"),
                "source_name": item.get("source_name"),
                "provenance_status": item.get("provenance_status"),
                "website": item.get("website"),
                "booking_url": item.get("booking_url"),
                "score": item.get("score"),
                "why": item.get("why"),
            }
            for item in items
        ]

        assistant = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=answer,
            sources=sources,
        )
        self.db.add(assistant)
        conversation.updated_at = utcnow()
        self.db.commit()
        self.db.refresh(assistant)
        self.db.refresh(conversation)
        record_audit(
            self.db,
            action="chat.message",
            user_id=user_id,
            entity="conversation",
            entity_id=conversation.id,
            detail={
                "urgency": safety.urgency,
                "provider": provider_name,
                "sources": len(sources),
            },
        )
        return conversation, assistant, safety, provider_name


def message_to_read(message: Message) -> ChatMessageRead:
    return ChatMessageRead(
        id=message.id,
        role=message.role,
        content=message.content,
        sources=[ChatSource(**source) for source in (message.sources or [])],
        created_at=message.created_at,
    )


def conversation_to_summary(conversation: Conversation) -> dict[str, Any]:
    return {
        "id": conversation.id,
        "title": conversation.title,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "message_count": len(conversation.messages),
    }
