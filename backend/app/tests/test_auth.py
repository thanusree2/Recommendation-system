"""Authentication endpoint tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"


def test_register_returns_user_without_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new@example.com",
            "password": "StrongPass123",
            "full_name": "New User",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == "new@example.com"
    assert "hashed_password" not in body
    assert "password" not in body


def test_duplicate_email_conflict(client: TestClient) -> None:
    payload = {"email": "dup@example.com", "password": "StrongPass123"}
    first = client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201
    second = client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409
    assert second.json()["code"] == "conflict"


def test_login_and_me(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "patient@example.com"


def test_login_wrong_password(client: TestClient, registered_user: dict[str, str]) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": registered_user["email"], "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "authentication_error"


def test_me_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_invalid_token_rejected(client: TestClient) -> None:
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert response.status_code == 401


def test_change_password(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/v1/auth/change-password",
        headers=auth_headers,
        json={"current_password": "StrongPass123", "new_password": "EvenStronger456"},
    )
    assert response.status_code == 200
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "patient@example.com", "password": "StrongPass123"},
    )
    assert old_login.status_code == 401
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "patient@example.com", "password": "EvenStronger456"},
    )
    assert new_login.status_code == 200


def test_oauth2_token_endpoint(client: TestClient, registered_user: dict[str, str]) -> None:
    response = client.post(
        "/api/v1/auth/token",
        data={
            "username": registered_user["email"],
            "password": registered_user["password"],
        },
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"


def test_oauth2_token_endpoint_trims_email_whitespace(
    client: TestClient, registered_user: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/auth/token",
        data={
            "username": f" {registered_user['email']} ",
            "password": registered_user["password"],
        },
    )
    assert response.status_code == 200, response.text
