"""AI assistant endpoints (conversation + RAG replies)."""

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.chat import (
    ChatMessageRequest,
    ChatReply,
    ConversationCreate,
    ConversationListResponse,
    ConversationRead,
    ConversationSummary,
)
from app.services.chat_service import (
    ChatService,
    conversation_to_summary,
    message_to_read,
)

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post(
    "/conversations",
    response_model=ConversationSummary,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    payload: ConversationCreate, user: CurrentUser, db: DbSession
) -> ConversationSummary:
    conversation = ChatService(db).create_conversation(user.id, payload.title)
    return ConversationSummary(**conversation_to_summary(conversation))


@router.get("/conversations", response_model=ConversationListResponse)
def list_conversations(user: CurrentUser, db: DbSession) -> ConversationListResponse:
    conversations = ChatService(db).list_conversations(user.id)
    items = [
        ConversationSummary(**conversation_to_summary(conversation))
        for conversation in conversations
    ]
    return ConversationListResponse(count=len(items), items=items)


@router.get("/conversations/{conversation_id}", response_model=ConversationRead)
def get_conversation(
    conversation_id: int, user: CurrentUser, db: DbSession
) -> ConversationRead:
    conversation = ChatService(db).get_conversation(user.id, conversation_id)
    messages = [message_to_read(message) for message in conversation.messages]
    return ConversationRead(
        **conversation_to_summary(conversation), messages=messages
    )


@router.delete(
    "/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_conversation(conversation_id: int, user: CurrentUser, db: DbSession) -> None:
    ChatService(db).delete_conversation(user.id, conversation_id)


@router.post(
    "/conversations/{conversation_id}/messages", response_model=ChatReply
)
def send_message(
    conversation_id: int,
    payload: ChatMessageRequest,
    user: CurrentUser,
    db: DbSession,
) -> ChatReply:
    _, assistant, safety, provider = ChatService(db).reply(
        user_id=user.id, conversation_id=conversation_id, content=payload.content
    )
    message = message_to_read(assistant)
    return ChatReply(
        conversation_id=conversation_id,
        provider=provider,
        urgency=safety.urgency,
        emergency_warning=safety.emergency_warning,
        disclaimer=safety.disclaimer,
        message=message,
        sources=message.sources,
    )
