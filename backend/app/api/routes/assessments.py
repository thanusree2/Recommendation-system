"""Symptom assessment endpoints (safety-first triage, not diagnosis)."""

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.assessment import (
    AssessmentListResponse,
    SymptomAssessmentRequest,
    SymptomAssessmentResponse,
)
from app.services.assessment_service import AssessmentService, assessment_to_response

router = APIRouter(prefix="/assessments", tags=["assessments"])


@router.post(
    "", response_model=SymptomAssessmentResponse, status_code=status.HTTP_201_CREATED
)
def create_assessment(
    payload: SymptomAssessmentRequest, user: CurrentUser, db: DbSession
) -> SymptomAssessmentResponse:
    assessment, _ = AssessmentService(db).create(user.id, payload)
    return SymptomAssessmentResponse(**assessment_to_response(assessment))


@router.get("", response_model=AssessmentListResponse)
def list_assessments(user: CurrentUser, db: DbSession) -> AssessmentListResponse:
    assessments = AssessmentService(db).list_assessments(user.id)
    items = [
        SymptomAssessmentResponse(**assessment_to_response(assessment))
        for assessment in assessments
    ]
    return AssessmentListResponse(count=len(items), items=items)


@router.get("/{assessment_id}", response_model=SymptomAssessmentResponse)
def get_assessment(
    assessment_id: int, user: CurrentUser, db: DbSession
) -> SymptomAssessmentResponse:
    assessment = AssessmentService(db).get_assessment(user.id, assessment_id)
    return SymptomAssessmentResponse(**assessment_to_response(assessment))
