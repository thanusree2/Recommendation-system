"""Security, auth edge cases, and API contract tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User

settings = get_settings()


def _user(db, email: str = "patient@example.com") -> User:
    return db.execute(select(User).where(User.email == email)).scalar_one()


# ---------------------------------------------------------------- unit tests
def test_password_hash_is_salted_and_verifiable() -> None:
    first = hash_password("SecretPass123")
    second = hash_password("SecretPass123")
    assert first != second
    assert first.startswith("pbkdf2_sha256$390000$")
    assert verify_password("SecretPass123", first)
    assert not verify_password("wrong", first)


@pytest.mark.parametrize("stored", ["", "garbage", "md5$1$aa$bb", "pbkdf2_sha256$x$aa$bb"])
def test_verify_password_rejects_malformed_hashes(stored: str) -> None:
    assert verify_password("anything", stored) is False


def test_unknown_email_still_runs_verification(db_session, monkeypatch) -> None:
    from app.services import auth_service

    calls: list[str] = []

    def fake_verify(password: str, stored: str) -> bool:
        calls.append(stored)
        return False

    monkeypatch.setattr(auth_service, "verify_password", fake_verify)
    with pytest.raises(AuthenticationError):
        auth_service.AuthService(db_session).authenticate("nobody@example.com", "x")
    assert len(calls) == 1


# --------------------------------------------------------------- token edges
def test_expired_token_rejected(
    client: TestClient, registered_user: dict[str, str], db_session
) -> None:
    user = _user(db_session)
    token, _ = create_access_token(subject=user.id, expires_minutes=-1)
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Token has expired"


def test_wrong_token_type_rejected(
    client: TestClient, registered_user: dict[str, str], db_session
) -> None:
    user = _user(db_session)
    payload = {
        "sub": str(user.id),
        "type": "refresh",
        "exp": int((datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp()),
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


def test_token_signed_with_wrong_key_rejected(
    client: TestClient, registered_user: dict[str, str], db_session
) -> None:
    user = _user(db_session)
    payload = {
        "sub": str(user.id),
        "type": "access",
        "exp": int((datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp()),
    }
    token = jwt.encode(
        payload, "a-different-secret-key-with-enough-length", algorithm="HS256"
    )
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


# ------------------------------------------------------------- account state
def test_inactive_user_cannot_login(
    client: TestClient, registered_user: dict[str, str], db_session
) -> None:
    user = _user(db_session)
    user.is_active = False
    db_session.commit()

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": registered_user["email"],
            "password": registered_user["password"],
        },
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "This account is inactive"


def test_inactive_user_token_rejected(
    client: TestClient, auth_headers: dict[str, str], db_session
) -> None:
    user = _user(db_session)
    user.is_active = False
    db_session.commit()
    response = client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 401
    assert response.json()["detail"] == "This account is inactive"


def test_deleted_user_token_rejected(
    client: TestClient, auth_headers: dict[str, str], db_session
) -> None:
    db_session.delete(_user(db_session))
    db_session.commit()
    response = client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 401
    assert response.json()["detail"] == "User no longer exists"


def test_missing_and_wrong_password_share_generic_error(
    client: TestClient, registered_user: dict[str, str]
) -> None:
    wrong = client.post(
        "/api/v1/auth/login",
        json={"email": registered_user["email"], "password": "wrong-password"},
    )
    missing = client.post(
        "/api/v1/auth/login",
        json={"email": "ghost@example.com", "password": "wrong-password"},
    )
    assert wrong.status_code == missing.status_code == 401
    assert wrong.json() == missing.json()


def test_login_email_is_case_insensitive(
    client: TestClient, registered_user: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": registered_user["email"].upper(),
            "password": registered_user["password"],
        },
    )
    assert response.status_code == 200, response.text


# --------------------------------------------------------------- auth routes
def test_change_password_wrong_current(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/auth/change-password",
        headers=auth_headers,
        json={"current_password": "wrong", "new_password": "NewStrongPass123"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Current password is incorrect"


def test_register_validation(client: TestClient) -> None:
    short = client.post(
        "/api/v1/auth/register",
        json={"email": "short@example.com", "password": "short"},
    )
    assert short.status_code == 422
    bad_email = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "StrongPass123"},
    )
    assert bad_email.status_code == 422


def test_logout(client: TestClient, auth_headers: dict[str, str]) -> None:
    assert client.post("/api/v1/auth/logout").status_code == 401
    response = client.post("/api/v1/auth/logout", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["message"] == "Logged out"


# ------------------------------------------------------------------ profile
def test_profile_partial_updates_preserve_other_fields(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    client.put(
        "/api/v1/profile",
        headers=auth_headers,
        json={"location": "Pune, India", "preferred_language": "mr"},
    )
    client.put(
        "/api/v1/profile", headers=auth_headers, json={"conditions": "asthma"}
    )
    body = client.get("/api/v1/profile", headers=auth_headers).json()
    assert body["location"] == "Pune, India"
    assert body["preferred_language"] == "mr"
    assert body["conditions"] == "asthma"


def test_profile_invalid_date(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.put(
        "/api/v1/profile",
        headers=auth_headers,
        json={"date_of_birth": "not-a-date"},
    )
    assert response.status_code == 422


# ------------------------------------------------------------ app-level docs
def test_root_and_openapi_contract(client: TestClient) -> None:
    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["api"] == "/api/v1"
    assert root.json()["ui"] == "/ui/"

    ui = client.get("/ui/")
    assert ui.status_code == 200
    assert "Aarogya Marg" in ui.text
    assert "/ui/styles.css" in ui.text
    assert "/ui/app.js" in ui.text
    assert client.get("/ui/styles.css").status_code == 200
    assert client.get("/ui/app.js").status_code == 200
    assert client.get("/ui/favicon.svg").status_code == 200

    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    document = schema.json()
    paths = document["paths"]
    assert "/api/v1/recommendations" in paths
    assert "/api/v1/recommendations/compare" in paths
    assert "/api/v1/engine/performance" in paths
    assert "/api/v1/chat/conversations" in paths
    assert "/api/v1/reports" in paths
    tag_names = [tag["name"] for tag in document["tags"]]
    assert tag_names[:6] == [
        "root",
        "health",
        "auth",
        "profile",
        "documents",
        "resources",
    ]
    report_operations = paths["/api/v1/reports"]
    assert report_operations["post"]["tags"] == ["documents"]
    schemes = document["components"]["securitySchemes"]
    assert any(scheme["type"] == "oauth2" for scheme in schemes.values())


def test_cors_preflight(client: TestClient) -> None:
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
