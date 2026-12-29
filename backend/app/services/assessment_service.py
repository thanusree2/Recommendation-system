"""Symptom assessment service."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.assessment import SymptomAssessment
from app.schemas.assessment import SymptomAssessmentRequest
from app.services.audit_service import record_audit
from app.services.safety_service import (
    DISCLAIMER,
    AssessmentResult,
    assess_symptoms,
    emergency_warning_for,
)


class AssessmentService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self, user_id: int, payload: SymptomAssessmentRequest
    ) -> tuple[SymptomAssessment, AssessmentResult]:
        text = " ".join(
            part
            for part in (payload.symptoms_text, payload.associated_symptoms)
            if part
        )
        result = assess_symptoms(text, severity=payload.severity)
        assessment = SymptomAssessment(
            user_id=user_id,
            symptoms_text=payload.symptoms_text,
            duration=payload.duration,
            severity=payload.severity,
            frequency=payload.frequency,
            associated_symptoms=payload.associated_symptoms,
            history=payload.history,
            urgency=result.urgency,
            concerns=result.concerns,
            recommended_specialty=result.recommended_specialty,
            next_steps=result.next_steps,
        )
        self.db.add(assessment)
        self.db.commit()
        self.db.refresh(assessment)
        record_audit(
            self.db,
            action="assessment.created",
            user_id=user_id,
            entity="symptom_assessment",
            entity_id=assessment.id,
            detail={"urgency": result.urgency},
        )
        return assessment, result

    def list_assessments(self, user_id: int) -> list[SymptomAssessment]:
        stmt = (
            select(SymptomAssessment)
            .where(SymptomAssessment.user_id == user_id)
            .order_by(SymptomAssessment.created_at.desc(), SymptomAssessment.id.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_assessment(self, user_id: int, assessment_id: int) -> SymptomAssessment:
        stmt = select(SymptomAssessment).where(
            SymptomAssessment.id == assessment_id,
            SymptomAssessment.user_id == user_id,
        )
        assessment = self.db.execute(stmt).scalar_one_or_none()
        if assessment is None:
            raise NotFoundError("Assessment not found")
        return assessment


def assessment_to_response(
    assessment: SymptomAssessment,
) -> dict:
    return {
        "id": assessment.id,
        "symptoms_text": assessment.symptoms_text,
        "duration": assessment.duration,
        "severity": assessment.severity,
        "frequency": assessment.frequency,
        "associated_symptoms": assessment.associated_symptoms,
        "history": assessment.history,
        "urgency": assessment.urgency,
        "concerns": assessment.concerns,
        "recommended_specialty": assessment.recommended_specialty,
        "next_steps": assessment.next_steps,
        "emergency_warning": emergency_warning_for(assessment.urgency),
        "disclaimer": DISCLAIMER,
        "created_at": assessment.created_at,
    }
