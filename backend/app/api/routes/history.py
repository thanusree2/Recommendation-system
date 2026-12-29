"""Unified activity history endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas.history import HistoryEventRead, HistoryResponse
from app.services.history_service import build_history

router = APIRouter(prefix="/history", tags=["history"])


@router.get("", response_model=HistoryResponse)
def get_history(
    user: CurrentUser,
    db: DbSession,
    limit: int = Query(default=50, ge=1, le=200),
) -> HistoryResponse:
    events = build_history(db, user.id, limit=limit)
    items = [
        HistoryEventRead(
            event_type=event.event_type,
            reference_id=event.reference_id,
            title=event.title,
            detail=event.detail,
            occurred_at=event.occurred_at,
        )
        for event in events
    ]
    return HistoryResponse(count=len(items), items=items)
