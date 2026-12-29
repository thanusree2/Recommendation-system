"""Tracker and appointment edge cases."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def _create_tracker(client, headers, **overrides):
    payload = {"tracker_type": "weight", **overrides}
    return client.post("/api/v1/trackers", json=payload, headers=headers)


def test_tracker_entry_pagination_and_tie_ordering(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    tracker_id = _create_tracker(client, auth_headers).json()["id"]
    for value in range(1, 6):
        response = client.post(
            f"/api/v1/trackers/{tracker_id}/entries",
            json={"value": value, "recorded_at": "2026-01-01T00:00:00"},
            headers=auth_headers,
        )
        assert response.status_code == 201, response.text

    first = client.get(
        f"/api/v1/trackers/{tracker_id}/entries",
        params={"limit": 2, "offset": 0},
        headers=auth_headers,
    ).json()
    second = client.get(
        f"/api/v1/trackers/{tracker_id}/entries",
        params={"limit": 2, "offset": 2},
        headers=auth_headers,
    ).json()
    third = client.get(
        f"/api/v1/trackers/{tracker_id}/entries",
        params={"limit": 2, "offset": 4},
        headers=auth_headers,
    ).json()

    assert [item["value"] for item in first["items"]] == [5.0, 4.0]
    assert [item["value"] for item in second["items"]] == [3.0, 2.0]
    assert [item["value"] for item in third["items"]] == [1.0]


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 501}, {"offset": -1}])
def test_tracker_entry_query_bounds(
    client: TestClient, auth_headers: dict[str, str], params: dict
) -> None:
    tracker_id = _create_tracker(client, auth_headers).json()["id"]
    response = client.get(
        f"/api/v1/trackers/{tracker_id}/entries", params=params, headers=auth_headers
    )
    assert response.status_code == 422


def test_empty_tracker_summary(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    tracker_id = _create_tracker(client, auth_headers, unit="kg").json()["id"]
    summary = client.get(
        f"/api/v1/trackers/{tracker_id}/summary", headers=auth_headers
    ).json()
    assert summary["count"] == 0
    assert summary["average"] is None
    assert summary["minimum"] is None
    assert summary["maximum"] is None
    assert summary["latest_value"] is None
    assert summary["latest_recorded_at"] is None
    assert summary["unit"] == "kg"


@pytest.mark.parametrize("literal", ["Infinity", "-Infinity", "NaN"])
def test_non_finite_tracker_values_rejected(
    client: TestClient, auth_headers: dict[str, str], literal: str
) -> None:
    tracker_id = _create_tracker(client, auth_headers).json()["id"]
    response = client.post(
        f"/api/v1/trackers/{tracker_id}/entries",
        content=f'{{"value": {literal}}}',
        headers={**auth_headers, "Content-Type": "application/json"},
    )
    assert response.status_code == 422


def test_tracker_partial_update_and_null_clears(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    tracker = _create_tracker(
        client, auth_headers, unit="kg", target="70"
    ).json()

    cleared = client.patch(
        f"/api/v1/trackers/{tracker['id']}",
        json={"unit": None},
        headers=auth_headers,
    ).json()
    assert cleared["unit"] is None
    assert cleared["target"] == "70"

    ignored = client.patch(
        f"/api/v1/trackers/{tracker['id']}",
        json={"is_enabled": None},
        headers=auth_headers,
    ).json()
    assert ignored["is_enabled"] is True


def test_tracker_notes_are_trimmed(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    tracker_id = _create_tracker(client, auth_headers).json()["id"]

    trimmed = client.post(
        f"/api/v1/trackers/{tracker_id}/entries",
        json={"value": 1, "note": "  hello  "},
        headers=auth_headers,
    ).json()
    blank = client.post(
        f"/api/v1/trackers/{tracker_id}/entries",
        json={"value": 2, "note": "   "},
        headers=auth_headers,
    ).json()

    assert trimmed["note"] == "hello"
    assert blank["note"] is None


def test_tracker_list_ordered_by_creation(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    first = _create_tracker(client, auth_headers, tracker_type="steps").json()["id"]
    second = _create_tracker(client, auth_headers, tracker_type="water").json()["id"]
    items = client.get("/api/v1/trackers", headers=auth_headers).json()["items"]
    assert [item["id"] for item in items] == [first, second]


def test_entry_delete_is_owner_scoped(
    client: TestClient, auth_headers: dict[str, str], other_user_headers: dict[str, str]
) -> None:
    tracker_id = _create_tracker(client, auth_headers).json()["id"]
    entry_id = client.post(
        f"/api/v1/trackers/{tracker_id}/entries",
        json={"value": 70},
        headers=auth_headers,
    ).json()["id"]

    response = client.delete(
        f"/api/v1/trackers/{tracker_id}/entries/{entry_id}",
        headers=other_user_headers,
    )
    assert response.status_code == 404


# ------------------------------------------------------------ appointments
def _create_appointment(client, headers, **overrides):
    payload = {"provider_name": "Demo Clinic", **overrides}
    return client.post("/api/v1/appointments", json=payload, headers=headers)


def test_appointment_list_is_newest_first(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    first = _create_appointment(client, auth_headers, provider_name="First").json()
    second = _create_appointment(client, auth_headers, provider_name="Second").json()
    items = client.get("/api/v1/appointments", headers=auth_headers).json()["items"]
    assert [item["id"] for item in items] == [second["id"], first["id"]]


def test_appointment_null_provider_and_status_are_ignored(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    appointment = _create_appointment(client, auth_headers).json()
    patched = client.patch(
        f"/api/v1/appointments/{appointment['id']}",
        json={"provider_name": None, "status": None, "notes": "updated"},
        headers=auth_headers,
    )
    assert patched.status_code == 200, patched.text
    data = patched.json()
    assert data["provider_name"] == "Demo Clinic"
    assert data["status"] == "planned"
    assert data["notes"] == "updated"


def test_appointment_null_scheduled_at_clears_it(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    appointment = _create_appointment(
        client, auth_headers, scheduled_at="2026-12-10T10:00:00"
    ).json()
    assert appointment["scheduled_at"] is not None
    patched = client.patch(
        f"/api/v1/appointments/{appointment['id']}",
        json={"scheduled_at": None},
        headers=auth_headers,
    ).json()
    assert patched["scheduled_at"] is None


def test_appointment_invalid_status_rejected(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    appointment = _create_appointment(client, auth_headers).json()
    response = client.patch(
        f"/api/v1/appointments/{appointment['id']}",
        json={"status": "waiting"},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_appointment_requires_provider_name(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    assert client.post(
        "/api/v1/appointments",
        json={"provider_name": ""},
        headers=auth_headers,
    ).status_code == 422


def test_appointment_rejects_zero_ids(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    for field in ("resource_id", "doctor_id", "facility_id"):
        response = client.post(
            "/api/v1/appointments",
            json={"provider_name": "Demo Clinic", field: 0},
            headers=auth_headers,
        )
        assert response.status_code == 422, (field, response.text)


def test_appointment_is_owner_scoped(
    client: TestClient, auth_headers: dict[str, str], other_user_headers: dict[str, str]
) -> None:
    appointment_id = _create_appointment(client, auth_headers).json()["id"]
    base = f"/api/v1/appointments/{appointment_id}"

    assert client.get(base, headers=other_user_headers).status_code == 404
    assert client.patch(
        base, json={"status": "completed"}, headers=other_user_headers
    ).status_code == 404
    assert client.delete(base, headers=other_user_headers).status_code == 404


def test_delete_missing_appointment(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    assert client.delete(
        "/api/v1/appointments/999999", headers=auth_headers
    ).status_code == 404
