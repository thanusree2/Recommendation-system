"""Tests for medical report upload, PDF extraction, and owner scoping."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.ocr.parser import parse_parameters

REPORT_TEXT = "\n".join(
    [
        "HbA1c: 6.4 %",
        "Fasting glucose: 110 mg/dL",
        "Total cholesterol: 180 mg/dL",
        "LDL cholesterol: 100 mg/dL",
        "Hemoglobin: 13.5 g/dL",
        "Blood pressure: 120/80 mmHg",
    ]
)


@pytest.fixture(autouse=True)
def _isolated_upload_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)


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


def _upload(client: TestClient, headers: dict[str, str], name: str, data: bytes, mime: str):
    return client.post(
        "/api/v1/reports",
        files={"file": (name, data, mime)},
        headers=headers,
    )


def test_upload_requires_auth(client: TestClient) -> None:
    response = _upload(client, {}, "report.pdf", _pdf_bytes(REPORT_TEXT), "application/pdf")
    assert response.status_code == 401


def test_pdf_upload_extracts_parameters(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = _upload(
        client, auth_headers, "bloodwork.pdf", _pdf_bytes(REPORT_TEXT), "application/pdf"
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["status"] == "processed"
    assert data["ocr_used"] is False
    assert data["error_message"] is None
    assert "not a diagnosis" in data["safety_note"]

    params = {item["test_name"]: item for item in data["parameters"]}
    assert params["HbA1c"]["value"] == "6.4"
    assert params["HbA1c"]["unit"] == "%"
    assert params["Fasting glucose"]["value"] == "110"
    assert params["Fasting glucose"]["unit"] == "mg/dL"
    assert params["Blood pressure"]["value"] == "120/80"
    assert params["Blood pressure"]["unit"] == "mmHg"
    assert all(item["needs_review"] is True for item in data["parameters"])
    assert all(item["confidence"] == 0.9 for item in data["parameters"])


def test_list_and_detail(client: TestClient, auth_headers: dict[str, str]) -> None:
    created = _upload(
        client, auth_headers, "bloodwork.pdf", _pdf_bytes(REPORT_TEXT), "application/pdf"
    ).json()

    listing = client.get("/api/v1/reports", headers=auth_headers)
    assert listing.status_code == 200, listing.text
    data = listing.json()
    assert data["count"] == 1
    assert data["items"][0]["parameter_count"] >= 5
    assert "raw_text" not in data["items"][0]

    detail = client.get(f"/api/v1/reports/{created['id']}", headers=auth_headers)
    assert detail.status_code == 200, detail.text
    assert "HbA1c" in detail.json()["raw_text"]


def test_delete_report(client: TestClient, auth_headers: dict[str, str]) -> None:
    created = _upload(
        client, auth_headers, "bloodwork.pdf", _pdf_bytes(REPORT_TEXT), "application/pdf"
    ).json()
    response = client.delete(f"/api/v1/reports/{created['id']}", headers=auth_headers)
    assert response.status_code == 204
    assert client.get(
        f"/api/v1/reports/{created['id']}", headers=auth_headers
    ).status_code == 404


def test_reports_are_owner_scoped(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = _upload(
        client, auth_headers, "bloodwork.pdf", _pdf_bytes(REPORT_TEXT), "application/pdf"
    ).json()

    other = {"email": "other@example.com", "password": "StrongPass123", "full_name": "Other"}
    assert client.post("/api/v1/auth/register", json=other).status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": other["email"], "password": other["password"]},
    )
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert client.get(
        f"/api/v1/reports/{created['id']}", headers=other_headers
    ).status_code == 404
    assert client.delete(
        f"/api/v1/reports/{created['id']}", headers=other_headers
    ).status_code == 404
    assert client.get(
        f"/api/v1/reports/{created['id']}", headers=auth_headers
    ).status_code == 200


@pytest.mark.parametrize(
    ("name", "data", "mime"),
    [
        ("notes.txt", b"hello", "text/plain"),
        ("fake.pdf", b"not a pdf", "application/pdf"),
        ("fake.png", b"not an image", "image/png"),
        ("empty.pdf", b"", "application/pdf"),
    ],
)
def test_rejects_invalid_uploads(
    client: TestClient,
    auth_headers: dict[str, str],
    name: str,
    data: bytes,
    mime: str,
) -> None:
    response = _upload(client, auth_headers, name, data, mime)
    assert response.status_code == 422


def test_parser_units_and_bp() -> None:
    parsed = parse_parameters(
        "Randomised report\nBP 130/85\nVitamin D 30 ng/ml\nTSH 2.1 mIU/L",
        base_confidence=0.6,
    )
    by_name = {item.test_name: item for item in parsed}
    assert by_name["Blood pressure"].value == "130/85"
    assert by_name["Blood pressure"].unit == "mmHg"
    assert by_name["Vitamin D"].unit == "ng/mL"
    assert by_name["TSH"].unit == "mIU/L"
    assert all(item.needs_review for item in parsed)
    assert all(item.confidence == 0.6 for item in parsed)
