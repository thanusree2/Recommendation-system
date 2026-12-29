"""Tracker CRUD, entries, and simple statistics."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import NotFoundError
from app.models.tracker import Tracker, TrackerEntry
from app.schemas.tracker import TrackerCreate, TrackerEntryCreate, TrackerUpdate


class TrackerService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get(self, user_id: int, tracker_id: int) -> Tracker:
        stmt = (
            select(Tracker)
            .options(selectinload(Tracker.entries))
            .where(Tracker.id == tracker_id, Tracker.user_id == user_id)
        )
        tracker = self.db.execute(stmt).scalar_one_or_none()
        if tracker is None:
            raise NotFoundError("Tracker not found")
        return tracker

    def create(self, user_id: int, payload: TrackerCreate) -> Tracker:
        tracker = Tracker(user_id=user_id, **payload.model_dump())
        self.db.add(tracker)
        self.db.commit()
        self.db.refresh(tracker)
        return tracker

    def list_trackers(self, user_id: int) -> list[Tracker]:
        stmt = (
            select(Tracker)
            .options(selectinload(Tracker.entries))
            .where(Tracker.user_id == user_id)
            .order_by(Tracker.id)
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_tracker(self, user_id: int, tracker_id: int) -> Tracker:
        return self._get(user_id, tracker_id)

    def update(
        self, user_id: int, tracker_id: int, payload: TrackerUpdate
    ) -> Tracker:
        tracker = self._get(user_id, tracker_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            if field == "is_enabled" and value is None:
                continue
            setattr(tracker, field, value)
        self.db.commit()
        self.db.refresh(tracker)
        return self._get(user_id, tracker_id)

    def delete(self, user_id: int, tracker_id: int) -> None:
        tracker = self._get(user_id, tracker_id)
        self.db.delete(tracker)
        self.db.commit()

    # ---------------------------------------------------------------- entries
    def add_entry(
        self, user_id: int, tracker_id: int, payload: TrackerEntryCreate
    ) -> TrackerEntry:
        tracker = self._get(user_id, tracker_id)
        data = payload.model_dump()
        if data.get("recorded_at") is None:
            data.pop("recorded_at", None)
        entry = TrackerEntry(tracker_id=tracker.id, **data)
        self.db.add(entry)
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def list_entries(
        self, user_id: int, tracker_id: int, *, limit: int = 100, offset: int = 0
    ) -> list[TrackerEntry]:
        tracker = self._get(user_id, tracker_id)
        stmt = (
            select(TrackerEntry)
            .where(TrackerEntry.tracker_id == tracker.id)
            .order_by(TrackerEntry.recorded_at.desc(), TrackerEntry.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.execute(stmt).scalars().all())

    def delete_entry(self, user_id: int, tracker_id: int, entry_id: int) -> None:
        tracker = self._get(user_id, tracker_id)
        stmt = select(TrackerEntry).where(
            TrackerEntry.id == entry_id, TrackerEntry.tracker_id == tracker.id
        )
        entry = self.db.execute(stmt).scalar_one_or_none()
        if entry is None:
            raise NotFoundError("Tracker entry not found")
        self.db.delete(entry)
        self.db.commit()

    def summary(self, user_id: int, tracker_id: int) -> dict:
        tracker = self._get(user_id, tracker_id)
        entries = sorted(
            tracker.entries, key=lambda item: (item.recorded_at, item.id)
        )
        values = [entry.value for entry in entries]
        latest = entries[-1] if entries else None
        return {
            "tracker_id": tracker.id,
            "tracker_type": tracker.tracker_type,
            "unit": tracker.unit,
            "target": tracker.target,
            "count": len(values),
            "average": sum(values) / len(values) if values else None,
            "minimum": min(values) if values else None,
            "maximum": max(values) if values else None,
            "latest_value": latest.value if latest else None,
            "latest_recorded_at": latest.recorded_at if latest else None,
        }


def tracker_to_read(tracker: Tracker) -> dict:
    entries = tracker.entries
    latest = max(entries, key=lambda item: (item.recorded_at, item.id)) if entries else None
    return {
        "id": tracker.id,
        "tracker_type": tracker.tracker_type,
        "unit": tracker.unit,
        "target": tracker.target,
        "is_enabled": tracker.is_enabled,
        "created_at": tracker.created_at,
        "entry_count": len(entries),
        "latest_value": latest.value if latest else None,
        "latest_recorded_at": latest.recorded_at if latest else None,
    }
