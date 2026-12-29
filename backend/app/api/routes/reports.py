"""Medical report endpoints (owner-scoped)."""

from __future__ import annotations

from fastapi import APIRouter, File, Query, UploadFile, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.directory import ReportInsightsResponse
from app.schemas.report import (
    ExtractedParameterRead,
    MedicalReportRead,
    MedicalReportSummary,
    ReportListResponse,
)
from app.services.insights_service import InsightsService
from app.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["documents"])


def _summary(report) -> MedicalReportSummary:
    return MedicalReportSummary(
        id=report.id,
        filename=report.filename,
        mime_type=report.mime_type,
        file_size=report.file_size,
        status=report.status,
        ocr_used=report.ocr_used,
        error_message=report.error_message,
        uploaded_at=report.uploaded_at,
        processed_at=report.processed_at,
        parameter_count=len(report.parameters),
    )


def _detail(report) -> MedicalReportRead:
    return MedicalReportRead(
        **_summary(report).model_dump(),
        raw_text=report.raw_text,
        parameters=[
            ExtractedParameterRead.model_validate(parameter)
            for parameter in report.parameters
        ],
    )


@router.post("", response_model=MedicalReportRead, status_code=status.HTTP_201_CREATED)
async def upload_report(
    user: CurrentUser,
    db: DbSession,
    file: UploadFile = File(...),
) -> MedicalReportRead:
    data = await file.read()
    report = ReportService(db).save_and_process(
        user_id=user.id,
        filename=file.filename or "upload",
        content_type=file.content_type,
        data=data,
    )
    return _detail(report)


@router.get("", response_model=ReportListResponse)
def list_reports(user: CurrentUser, db: DbSession) -> ReportListResponse:
    reports = ReportService(db).list_reports(user.id)
    items = [_summary(report) for report in reports]
    return ReportListResponse(count=len(items), items=items)


@router.get("/{report_id}", response_model=MedicalReportRead)
def get_report(report_id: int, user: CurrentUser, db: DbSession) -> MedicalReportRead:
    report = ReportService(db).get_report(user.id, report_id)
    return _detail(report)


@router.post("/{report_id}/insights", response_model=ReportInsightsResponse)
def report_insights(
    report_id: int,
    user: CurrentUser,
    db: DbSession,
    top_k: int = Query(default=6, ge=1, le=20),
) -> ReportInsightsResponse:
    return InsightsService(db).for_report(
        user_id=user.id, report_id=report_id, top_k=top_k
    )


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(report_id: int, user: CurrentUser, db: DbSession) -> None:
    ReportService(db).delete_report(user.id, report_id)
