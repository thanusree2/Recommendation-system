"""Medical report upload, extraction, and owner-scoped access."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.database.base import utcnow
from app.models.report import ExtractedParameter, MedicalReport
from app.ocr.extractor import extract_text
from app.ocr.parser import parse_parameters
from app.services.audit_service import record_audit

logger = get_logger(__name__)

_ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".bmp": "image/bmp",
    ".webp": "image/webp",
}


class ReportService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()

    # ------------------------------------------------------------- validation
    def _validate(self, filename: str, data: bytes) -> tuple[str, str]:
        suffix = Path(filename).suffix.lower()
        if suffix not in _ALLOWED_TYPES:
            raise ValidationError(
                f"Unsupported file type {suffix or '(none)'}. "
                f"Allowed: {', '.join(sorted(_ALLOWED_TYPES))}"
            )
        if not data:
            raise ValidationError("Uploaded file is empty")
        max_bytes = self.settings.max_upload_mb * 1024 * 1024
        if len(data) > max_bytes:
            raise ValidationError(
                f"File exceeds the {self.settings.max_upload_mb} MB limit"
            )
        mime_type = _ALLOWED_TYPES[suffix]

        if suffix == ".pdf" and not data.startswith(b"%PDF"):
            raise ValidationError("File does not look like a valid PDF")
        if suffix != ".pdf":
            try:
                from io import BytesIO

                from PIL import Image

                Image.open(BytesIO(data)).verify()
            except Exception as exc:  # noqa: BLE001
                raise ValidationError("File does not look like a valid image") from exc
        return suffix, mime_type

    # ------------------------------------------------------------- upload
    def save_and_process(
        self, *, user_id: int, filename: str, content_type: str | None, data: bytes
    ) -> MedicalReport:
        safe_name = Path(filename or "upload").name
        suffix, mime_type = self._validate(safe_name, data)

        relative = Path("reports") / str(user_id) / f"{uuid4().hex}{suffix}"
        destination = self.settings.upload_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)

        report = MedicalReport(
            user_id=user_id,
            filename=safe_name,
            storage_path=str(destination),
            mime_type=mime_type,
            file_size=len(data),
            status="processing",
        )
        self.db.add(report)
        self.db.flush()
        self._process(report)
        self.db.commit()
        self.db.refresh(report)
        record_audit(
            self.db,
            action="report.uploaded",
            user_id=user_id,
            entity="medical_report",
            entity_id=report.id,
            detail={
                "filename": report.filename,
                "status": report.status,
                "ocr_used": report.ocr_used,
            },
        )
        return report

    def _process(self, report: MedicalReport) -> None:
        path = Path(report.storage_path)
        try:
            extraction = extract_text(path, report.mime_type)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Report processing crashed")
            report.status = "failed"
            report.error_message = f"processing_failed: {exc}"
            return

        report.ocr_used = extraction.used_ocr
        report.raw_text = extraction.text or None
        report.error_message = extraction.error

        if not extraction.text:
            if extraction.error and extraction.error.startswith("ocr_unavailable"):
                report.status = "ocr_unavailable"
            elif extraction.error:
                report.status = "failed"
            else:
                report.status = "processed"
            return

        base_confidence = 0.6 if extraction.used_ocr else 0.9
        for parameter in parse_parameters(
            extraction.text, base_confidence=base_confidence
        ):
            report.parameters.append(ExtractedParameter(**parameter.to_fields()))
        report.status = "processed"
        report.processed_at = utcnow()

    # ------------------------------------------------------------- queries
    def list_reports(self, user_id: int) -> list[MedicalReport]:
        stmt = (
            select(MedicalReport)
            .options(selectinload(MedicalReport.parameters))
            .where(MedicalReport.user_id == user_id)
            .order_by(MedicalReport.uploaded_at.desc(), MedicalReport.id.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_report(self, user_id: int, report_id: int) -> MedicalReport:
        stmt = (
            select(MedicalReport)
            .options(selectinload(MedicalReport.parameters))
            .where(
                MedicalReport.id == report_id,
                MedicalReport.user_id == user_id,
            )
        )
        report = self.db.execute(stmt).scalar_one_or_none()
        if report is None:
            raise NotFoundError("Report not found")
        return report

    def delete_report(self, user_id: int, report_id: int) -> None:
        report = self.get_report(user_id, report_id)
        path = Path(report.storage_path)
        self.db.delete(report)
        self.db.commit()
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:  # pragma: no cover - best effort cleanup
            logger.warning("Could not delete report file %s: %s", path, exc)
        record_audit(
            self.db,
            action="report.deleted",
            user_id=user_id,
            entity="medical_report",
            entity_id=report_id,
        )
