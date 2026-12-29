"""Health tracker endpoints (owner-scoped)."""

from __future__ import annotations

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.tracker import (
    TrackerCreate,
    TrackerEntryCreate,
    TrackerEntryListResponse,
    TrackerEntryRead,
    TrackerListResponse,
    TrackerRead,
    TrackerSummary,
    TrackerUpdate,
)
from app.services.tracker_service import TrackerService, tracker_to_read

router = APIRouter(prefix="/trackers", tags=["trackers"])


@router.post("", response_model=TrackerRead, status_code=status.HTTP_201_CREATED)
def create_tracker(
    payload: TrackerCreate, user: CurrentUser, db: DbSession
) -> TrackerRead:
    tracker = TrackerService(db).create(user.id, payload)
    return TrackerRead(**tracker_to_read(tracker))


@router.get("", response_model=TrackerListResponse)
def list_trackers(user: CurrentUser, db: DbSession) -> TrackerListResponse:
    trackers = TrackerService(db).list_trackers(user.id)
    items = [TrackerRead(**tracker_to_read(tracker)) for tracker in trackers]
    return TrackerListResponse(count=len(items), items=items)


@router.get("/{tracker_id}", response_model=TrackerRead)
def get_tracker(tracker_id: int, user: CurrentUser, db: DbSession) -> TrackerRead:
    tracker = TrackerService(db).get_tracker(user.id, tracker_id)
    return TrackerRead(**tracker_to_read(tracker))


@router.patch("/{tracker_id}", response_model=TrackerRead)
def update_tracker(
    tracker_id: int, payload: TrackerUpdate, user: CurrentUser, db: DbSession
) -> TrackerRead:
    tracker = TrackerService(db).update(user.id, tracker_id, payload)
    return TrackerRead(**tracker_to_read(tracker))


@router.delete("/{tracker_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tracker(tracker_id: int, user: CurrentUser, db: DbSession) -> None:
    TrackerService(db).delete(user.id, tracker_id)


@router.post(
    "/{tracker_id}/entries",
    response_model=TrackerEntryRead,
    status_code=status.HTTP_201_CREATED,
)
def add_entry(
    tracker_id: int,
    payload: TrackerEntryCreate,
    user: CurrentUser,
    db: DbSession,
) -> TrackerEntryRead:
    entry = TrackerService(db).add_entry(user.id, tracker_id, payload)
    return TrackerEntryRead.model_validate(entry)


@router.get("/{tracker_id}/entries", response_model=TrackerEntryListResponse)
def list_entries(
    tracker_id: int,
    user: CurrentUser,
    db: DbSession,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> TrackerEntryListResponse:
    entries = TrackerService(db).list_entries(
        user.id, tracker_id, limit=limit, offset=offset
    )
    items = [TrackerEntryRead.model_validate(entry) for entry in entries]
    return TrackerEntryListResponse(count=len(items), items=items)


@router.get("/{tracker_id}/summary", response_model=TrackerSummary)
def tracker_summary(
    tracker_id: int, user: CurrentUser, db: DbSession
) -> TrackerSummary:
    return TrackerSummary(**TrackerService(db).summary(user.id, tracker_id))


@router.delete(
    "/{tracker_id}/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_entry(
    tracker_id: int, entry_id: int, user: CurrentUser, db: DbSession
) -> None:
    TrackerService(db).delete_entry(user.id, tracker_id, entry_id)
