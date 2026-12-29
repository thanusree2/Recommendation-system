"""Unified, user-scoped activity history."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.assessment import RecommendationLog, SymptomAssessment
from app.models.report import MedicalReport
from app.models.resource import Appointment
from app.models.tracker import Tracker, TrackerEntry


@dataclass
class HistoryEvent:
    event_type: str
    reference_id: int
    title: str
    detail: str | None
    occurred_at: datetime


def _naive_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def build_history(db: Session, user_id: int, *, limit: int = 50) -> list[HistoryEvent]:
    events: list[HistoryEvent] = []

    assessments = db.execute(
        select(SymptomAssessment)
        .where(SymptomAssessment.user_id == user_id)
        .order_by(SymptomAssessment.created_at.desc())
        .limit(limit)
    ).scalars()
    for assessment in assessments:
        events.append(
            HistoryEvent(
                event_type="assessment",
                reference_id=assessment.id,
                title="Symptom assessment",
                detail=f"{assessment.urgency} urgency",
                occurred_at=_naive_utc(assessment.created_at),
            )
        )

    recommendations = db.execute(
        select(RecommendationLog)
        .where(RecommendationLog.user_id == user_id)
        .order_by(RecommendationLog.created_at.desc())
        .limit(limit)
    ).scalars()
    for log in recommendations:
        events.append(
            HistoryEvent(
                event_type="recommendation",
                reference_id=log.id,
                title=f"Recommendations: {log.query_text[:80]}",
                detail=f"{log.backend} backend; {len(log.results)} results",
                occurred_at=_naive_utc(log.created_at),
            )
        )

    reports = db.execute(
        select(MedicalReport)
        .where(MedicalReport.user_id == user_id)
        .order_by(MedicalReport.uploaded_at.desc())
        .limit(limit)
    ).scalars()
    for report in reports:
        events.append(
            HistoryEvent(
                event_type="report",
                reference_id=report.id,
                title=f"Report: {report.filename}",
                detail=report.status,
                occurred_at=_naive_utc(report.uploaded_at),
            )
        )

    appointments = db.execute(
        select(Appointment)
        .where(Appointment.user_id == user_id)
        .order_by(Appointment.created_at.desc())
        .limit(limit)
    ).scalars()
    for appointment in appointments:
        events.append(
            HistoryEvent(
                event_type="appointment",
                reference_id=appointment.id,
                title=f"Appointment: {appointment.provider_name}",
                detail=appointment.status,
                occurred_at=_naive_utc(appointment.created_at),
            )
        )

    entries = db.execute(
        select(TrackerEntry, Tracker)
        .join(Tracker, Tracker.id == TrackerEntry.tracker_id)
        .where(Tracker.user_id == user_id)
        .order_by(TrackerEntry.recorded_at.desc())
        .limit(limit)
    ).all()
    for entry, tracker in entries:
        unit = f" {tracker.unit}" if tracker.unit else ""
        events.append(
            HistoryEvent(
                event_type="tracker",
                reference_id=entry.id,
                title=f"{tracker.tracker_type}: {entry.value:g}{unit}",
                detail=entry.note,
                occurred_at=_naive_utc(entry.recorded_at),
            )
        )

    events.sort(key=lambda event: event.occurred_at, reverse=True)
    return events[:limit]
