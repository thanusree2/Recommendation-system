"""Report upload, OCR fallback, and parser edge cases."""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import get_settings
from app.ocr.parser import parse_parameters

REPORT_TEXT = "\n".join(
    ["HbA1c: 6.4 %", "Fasting glucose: 110 mg/dL", "Blood pressure: 120/80 mmHg"]
)


@pytest.fixture(autouse=True)
def _isolated_uploads(tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    monkeypatch.setattr(settings, "max_upload_mb", 10)


def _pdf_bytes(text: str) -> bytes:
    import fitz

    document = fitz.open()
    page = document.new_page()
    y = 72
    for line in text.splitlines():
        page.insert_text((72, y), line)
        y += 16
    data = document.tobytes()
    document.close()
    return data


def _png_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (12, 12), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def _upload(
    client: TestClient, headers: dict[str, str], name: str, data: bytes, mime: str
):
    return client.post(
        "/api/v1/reports",
        files={"file": (name, data, mime)},
        headers=headers,
    )


def test_filename_traversal_is_sanitised(
    client: TestClient, auth_headers: dict[str, str], tmp_path
) -> None:
    response = _upload(
        client,
        auth_headers,
        "../../evil.pdf",
        _pdf_bytes(REPORT_TEXT),
        "application/pdf",
    )
    assert response.status_code == 201, response.text
    assert response.json()["filename"] == "evil.pdf"

    stored = list(tmp_path.rglob("*.pdf"))
    assert len(stored) == 1
    assert stored[0].is_relative_to(tmp_path)


def test_scanned_image_without_tesseract_is_graceful(
    client: TestClient, auth_headers: dict[str, str], monkeypatch
) -> None:
    monkeypatch.setattr(
        "app.ocr.extractor.tesseract_available", lambda: False
    )
    response = _upload(
        client, auth_headers, "scan.png", _png_bytes(), "image/png"
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["status"] == "ocr_unavailable"
    assert data["ocr_used"] is False
    assert "Tesseract" in data["error_message"]


def test_image_ocr_success_uses_lower_confidence(
    client: TestClient, auth_headers: dict[str, str], monkeypatch
) -> None:
    monkeypatch.setattr("app.ocr.extractor.tesseract_available", lambda: True)
    monkeypatch.setattr(
        "app.ocr.extractor._ocr_image_bytes", lambda data: "HbA1c: 7.1 %"
    )
    response = _upload(
        client, auth_headers, "scan.png", _png_bytes(), "image/png"
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["status"] == "processed"
    assert data["ocr_used"] is True
    assert data["error_message"] is None
    parameter = data["parameters"][0]
    assert parameter["test_name"] == "HbA1c"
    assert parameter["value"] == "7.1"
    assert parameter["confidence"] == 0.6


def test_processing_crash_marks_report_failed(
    client: TestClient, auth_headers: dict[str, str], monkeypatch
) -> None:
    def boom(path, mime_type):
        raise RuntimeError("boom")

    monkeypatch.setattr("app.services.report_service.extract_text", boom)
    response = _upload(
        client, auth_headers, "report.pdf", _pdf_bytes(REPORT_TEXT), "application/pdf"
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["status"] == "failed"
    assert "processing_failed: boom" in data["error_message"]


def test_corrupt_pdf_is_not_mislabelled_as_ocr_unavailable(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = _upload(
        client,
        auth_headers,
        "broken.pdf",
        b"%PDF-1.4\nthis is not a real pdf",
        "application/pdf",
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["status"] == "failed"
    assert data["error_message"].startswith("extraction_failed")


def test_upload_size_limit(
    client: TestClient, auth_headers: dict[str, str], monkeypatch
) -> None:
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    response = _upload(
        client, auth_headers, "report.pdf", _pdf_bytes(REPORT_TEXT), "application/pdf"
    )
    assert response.status_code == 422
    assert "limit" in response.json()["detail"]


def test_reports_list_newest_first(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    first = _upload(
        client, auth_headers, "first.pdf", _pdf_bytes(REPORT_TEXT), "application/pdf"
    ).json()
    second = _upload(
        client, auth_headers, "second.pdf", _pdf_bytes(REPORT_TEXT), "application/pdf"
    ).json()

    listing = client.get("/api/v1/reports", headers=auth_headers).json()
    assert [item["id"] for item in listing["items"]] == [second["id"], first["id"]]


def test_delete_missing_report(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    assert client.delete("/api/v1/reports/999999", headers=auth_headers).status_code == 404


def test_parser_edge_cases() -> None:
    assert parse_parameters("") == []
    assert parse_parameters("No lab values in this text") == []

    parsed = parse_parameters("HBA1C 6.1 %\nldl 90 mg/dl\nTSH 1.8 mIU/L")
    by_name = {item.test_name: item for item in parsed}
    assert by_name["HbA1c"].value == "6.1"
    assert by_name["HbA1c"].unit == "%"
    assert by_name["LDL cholesterol"].unit == "mg/dL"
    assert by_name["TSH"].unit == "mIU/L"
    assert all(item.needs_review for item in parsed)
