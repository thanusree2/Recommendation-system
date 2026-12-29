"""Tests for recommendation + engine API integration."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _engine_payload(**overrides):
    payload = {
        "query_embedding": [1.0, 0.0, 0.0],
        "candidates": [
            {"item_id": "a", "embedding": [1.0, 0.0, 0.0]},
            {"item_id": "b", "embedding": [0.0, 1.0, 0.0]},
            {"item_id": "c", "embedding": [0.6, 0.8, 0.0]},
        ],
        "top_k": 3,
        "backend": "python",
        "metric": "cosine",
    }
    payload.update(overrides)
    return payload


def test_engine_backends(client: TestClient) -> None:
    response = client.get("/api/v1/engine/backends")
    assert response.status_code == 200, response.text
    data = response.json()
    assert "numpy" in data["available"]
    assert "python" in data["available"]
    assert data["default"] in data["available"]


def test_engine_requires_auth(client: TestClient) -> None:
    response = client.post("/api/v1/engine/recommend", json=_engine_payload())
    assert response.status_code == 401

    compare_payload = _engine_payload()
    compare_payload.pop("backend")
    response = client.post("/api/v1/engine/compare", json=compare_payload)
    assert response.status_code == 401


def test_engine_ranks_with_python_backend(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/engine/recommend", json=_engine_payload(), headers=auth_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["backend"] == "python"
    assert data["fallback_used"] is False
    ids = [item["item_id"] for item in data["recommendations"]]
    assert ids[0] == "a"
    scores = [item["score"] for item in data["recommendations"]]
    assert scores == sorted(scores, reverse=True)


def test_engine_unknown_backend(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/engine/recommend",
        json=_engine_payload(backend="quantum_gpu"),
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert "Unknown engine backend" in response.json()["detail"]


def test_engine_cuda_falls_back_honestly(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/engine/recommend",
        json=_engine_payload(backend="cuda"),
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["requested_backend"] == "cuda"
    assert data["backend"] == "numpy"
    assert data["fallback_used"] is True


def test_engine_dimension_mismatch(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    payload = _engine_payload()
    payload["candidates"][0]["embedding"] = [1.0, 0.0]
    response = client.post(
        "/api/v1/engine/recommend", json=payload, headers=auth_headers
    )
    assert response.status_code == 422


def test_engine_compare_reports_cpu_and_gpu_honestly(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    payload = _engine_payload()
    payload.pop("backend")
    response = client.post(
        "/api/v1/engine/compare", json=payload, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["cpu"]["backend"] == "numpy"
    assert data["cpu"]["recommendations"][0]["item_id"] == "a"
    if data["gpu_available"]:
        assert data["gpu"] is not None
        assert data["gpu"]["backend"] == "cuda"
        assert data["topk_match"] is not None
    else:
        assert data["gpu"] is None
        assert "CUDA" in data["message"]


def test_engine_performance_reads_benchmark_artifact(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/engine/performance")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["available"] is True
    assert data["rows"]
    assert {"device", "dtype", "total_ms"} <= set(data["rows"][0])
    assert data["dataset"]["n"] == 100000


def test_recommendation_requires_auth(
    client: TestClient, seeded_resources: int
) -> None:
    response = client.post(
        "/api/v1/recommendations", json={"query_text": "blood pressure"}
    )
    assert response.status_code == 401


def test_recommendation_compare_reports_cpu_and_gpu(
    client: TestClient, auth_headers: dict[str, str], seeded_resources: int
) -> None:
    response = client.post(
        "/api/v1/recommendations/compare",
        json={
            "query_text": "high blood pressure and heart healthy diet",
            "top_k": 3,
        },
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["cpu"]["backend"] == "numpy"
    assert data["cpu"]["count"] == 3
    assert data["cpu"]["items"][0]["resource_id"]
    assert "not a medical diagnosis" in data["safety_note"]
    if data["gpu_available"]:
        assert data["gpu"] is not None
        assert data["gpu"]["backend"] == "cuda"
        assert data["topk_match"] is not None
    else:
        assert data["gpu"] is None
        assert "CUDA" in data["message"]


def test_recommendation_compare_requires_auth(client: TestClient) -> None:
    response = client.post(
        "/api/v1/recommendations/compare",
        json={"query_text": "blood pressure"},
    )
    assert response.status_code == 401


def test_recommendation_returns_ranked_items(
    client: TestClient, auth_headers: dict[str, str], seeded_resources: int
) -> None:
    response = client.post(
        "/api/v1/recommendations",
        json={
            "query_text": "high blood pressure and heart healthy diet",
            "top_k": 5,
            "backend": "numpy",
        },
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["count"] == 5
    assert data["backend"] == "numpy"
    assert data["fallback_used"] is False
    scores = [item["score"] for item in data["items"]]
    assert scores == sorted(scores, reverse=True)
    assert all(item["provenance_status"] == "synthetic_demo" for item in data["items"])
    assert "not a medical diagnosis" in data["safety_note"]
    assert all(item["why"] for item in data["items"])


def test_recommendation_filter_by_type(
    client: TestClient, auth_headers: dict[str, str], seeded_resources: int
) -> None:
    response = client.post(
        "/api/v1/recommendations",
        json={
            "query_text": "salt sodium cooking",
            "resource_type": "nutrition",
            "top_k": 3,
        },
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["count"] == 3
    assert {item["resource_type"] for item in data["items"]} == {"nutrition"}


def test_recommendation_blank_query(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/recommendations",
        json={"query_text": "   "},
        headers=auth_headers,
    )
    assert response.status_code == 422
