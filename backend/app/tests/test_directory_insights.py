"""Demo directory, doctor-aware booking, and report insight tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings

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


def _upload_report(client: TestClient, headers: dict[str, str]) -> dict:
    response = client.post(
        "/api/v1/reports",
        files={
            "file": (
                "bloodwork.pdf",
                _pdf_bytes(REPORT_TEXT),
                "application/pdf",
            )
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_seed_demo_endpoint_is_idempotent(
    client: TestClient, superuser_headers: dict[str, str]
) -> None:
    first = client.post(
        "/api/v1/ingestion/seed-demo", headers=superuser_headers
    )
    assert first.status_code == 200, first.text
    data = first.json()
    assert data["created_resources"] == 28
    assert data["created_affiliations"] == 11
    assert data["total_resources"] == 28
    assert data["total_affiliations"] == 11

    second = client.post(
        "/api/v1/ingestion/seed-demo", headers=superuser_headers
    )
    assert second.status_code == 200, second.text
    assert second.json()["created_resources"] == 0
    assert second.json()["created_affiliations"] == 0


def test_seed_demo_requires_superuser(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/ingestion/seed-demo", headers=auth_headers
    )
    assert response.status_code == 403


def test_directory_doctors_specialties_and_facilities(
    client: TestClient, seeded_resources: int
) -> None:
    doctors = client.get("/api/v1/directory/doctors")
    assert doctors.status_code == 200, doctors.text
    data = doctors.json()
    assert data["count"] == 10
    assert all(item["name"] for item in data["items"])
    assert all(
        item["booking_url"].startswith("https://example.invalid/")
        for item in data["items"]
    )

    filtered = client.get(
        "/api/v1/directory/doctors", params={"condition": "diabetes"}
    )
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()["count"] >= 1
    assert any(
        item["specialty"] == "Endocrinology"
        for item in filtered.json()["items"]
    )

    specialties = client.get("/api/v1/directory/specialties")
    assert specialties.status_code == 200, specialties.text
    counts = {
        item["specialty"]: item["doctor_count"]
        for item in specialties.json()["items"]
    }
    assert counts["Endocrinology"] == 1
    assert counts["Cardiology"] == 1

    facilities = client.get("/api/v1/directory/facilities")
    assert facilities.status_code == 200, facilities.text
    assert facilities.json()["count"] == 2
    assert sum(
        item["doctor_count"] for item in facilities.json()["items"]
    ) == 11


def test_directory_doctor_detail_and_missing(
    client: TestClient, seeded_resources: int
) -> None:
    doctors = client.get("/api/v1/directory/doctors").json()["items"]
    doctor = doctors[0]

    detail = client.get(f"/api/v1/directory/doctors/{doctor['id']}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["id"] == doctor["id"]
    assert detail.json()["affiliations"]

    missing = client.get("/api/v1/directory/doctors/999999")
    assert missing.status_code == 404
    assert missing.json()["code"] == "not_found"


def test_booking_with_doctor_id_autofills_directory_fields(
    client: TestClient, auth_headers: dict[str, str], seeded_resources: int
) -> None:
    doctor = client.get(
        "/api/v1/directory/doctors", params={"condition": "diabetes"}
    ).json()["items"][0]

    created = client.post(
        "/api/v1/appointments",
        json={"doctor_id": doctor["id"], "notes": "Demo booking"},
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text
    appointment = created.json()
    assert appointment["doctor_id"] == doctor["id"]
    assert appointment["provider_name"] == doctor["name"]
    assert appointment["specialty"] == "Endocrinology"
    assert appointment["facility_id"] is not None
    assert appointment["facility_name"]
    assert appointment["booking_source"] == "directory_demo_link"
    assert appointment["external_url"].startswith("https://example.invalid/")


def test_booking_rejects_unaffiliated_facility(
    client: TestClient, auth_headers: dict[str, str], seeded_resources: int
) -> None:
    doctor = client.get(
        "/api/v1/directory/doctors", params={"condition": "diabetes"}
    ).json()["items"][0]
    facilities = client.get("/api/v1/directory/facilities").json()["items"]
    clinic = next(
        item for item in facilities if item["resource_type"] == "clinic"
    )

    response = client.post(
        "/api/v1/appointments",
        json={"doctor_id": doctor["id"], "facility_id": clinic["id"]},
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_report_insights_include_videos_and_bookings(
    client: TestClient,
    auth_headers: dict[str, str],
    other_user_headers: dict[str, str],
    seeded_resources: int,
) -> None:
    report = _upload_report(client, auth_headers)

    response = client.post(
        f"/api/v1/reports/{report['id']}/insights",
        params={"top_k": 20},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["report_id"] == report["id"]
    assert data["status"] == "processed"
    assert "HbA1c" in data["query_used"]
    assert "Endocrinology" in data["related_specialties"]
    assert data["suggestions"]
    assert data["videos"]
    assert len(data["doctors"]) == 3
    assert len(data["bookings"]) == 3
    assert all(
        item["booking_url"].startswith("https://example.invalid/")
        for item in data["bookings"]
    )
    assert "not a diagnosis" in data["safety_note"]
    assert "synthetic" in data["disclaimer"].lower()

    other = client.post(
        f"/api/v1/reports/{report['id']}/insights",
        headers=other_user_headers,
    )
    assert other.status_code == 404
