"""Resource search, recommendation, and engine edge cases."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.models.resource import HealthcareResource


def test_pagination_returns_disjoint_pages(
    client: TestClient, seeded_resources: int
) -> None:
    all_ids = [
        item["id"]
        for item in client.get(
            "/api/v1/resources", params={"limit": 200}
        ).json()["items"]
    ]
    first = client.get(
        "/api/v1/resources", params={"limit": 4, "offset": 0}
    ).json()
    second = client.get(
        "/api/v1/resources", params={"limit": 4, "offset": 4}
    ).json()

    assert first["count"] == 4
    assert second["count"] == 4
    assert [item["id"] for item in first["items"]] == all_ids[:4]
    assert [item["id"] for item in second["items"]] == all_ids[4:8]
    assert set(item["id"] for item in first["items"]).isdisjoint(
        item["id"] for item in second["items"]
    )


def test_city_and_language_filters(
    client: TestClient, seeded_resources: int
) -> None:
    pune = client.get("/api/v1/resources", params={"city": "pune"}).json()
    assert pune["count"] == 12
    assert all("Pune" in item["city"] for item in pune["items"])

    marathi = client.get(
        "/api/v1/resources", params={"language": "mr"}
    ).json()
    assert marathi["count"] == 0


@pytest.mark.parametrize("wildcard", ["%", "_", "100%"])
def test_like_wildcards_are_escaped(
    client: TestClient, seeded_resources: int, wildcard: str
) -> None:
    response = client.get("/api/v1/resources", params={"q": wildcard})
    assert response.status_code == 200
    assert response.json()["count"] == 0


def test_literal_search_still_works(
    client: TestClient, seeded_resources: int
) -> None:
    response = client.get("/api/v1/resources", params={"q": "asthma"})
    assert response.json()["count"] >= 1


def test_inactive_resource_hidden_from_list_and_detail(
    client: TestClient, seeded_resources: int, db_session
) -> None:
    article = client.get(
        "/api/v1/resources", params={"resource_type": "article"}
    ).json()["items"][0]
    resource = db_session.get(HealthcareResource, article["id"])
    resource.is_active = False
    db_session.commit()

    listing = client.get(
        "/api/v1/resources", params={"resource_type": "article"}
    ).json()
    assert listing["count"] == 4

    detail = client.get(f"/api/v1/resources/{article['id']}")
    assert detail.status_code == 404

    counts = client.get("/api/v1/resources/types").json()["counts"]
    article_count = {row["resource_type"]: row["count"] for row in counts}["article"]
    assert article_count == 4


def test_recommendation_with_empty_catalog(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/recommendations",
        json={"query_text": "blood pressure", "top_k": 5},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["count"] == 0
    assert data["items"] == []
    assert data["backend"] == "numpy"
    assert data["safety_note"]


def test_recommendation_dot_metric(
    client: TestClient, auth_headers: dict[str, str], seeded_resources: int
) -> None:
    response = client.post(
        "/api/v1/recommendations",
        json={"query_text": "heart healthy diet", "metric": "dot", "top_k": 4},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["metric"] == "dot"
    scores = [item["score"] for item in data["items"]]
    assert scores == sorted(scores, reverse=True)


def test_requested_cpp_backend_is_reported_honestly(
    client: TestClient, auth_headers: dict[str, str], seeded_resources: int
) -> None:
    response = client.post(
        "/api/v1/recommendations",
        json={"query_text": "asthma", "backend": "cpp", "top_k": 3},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["requested_backend"] == "cpp"
    assert data["backend"] in {"cpp", "numpy"}
    if data["backend"] == "numpy":
        assert data["fallback_used"] is True
    else:
        assert data["fallback_used"] is False


def test_embedding_is_refreshed_when_model_or_dimension_changes(
    client: TestClient,
    auth_headers: dict[str, str],
    seeded_resources: int,
    db_session,
) -> None:
    resource_id = client.get("/api/v1/resources").json()["items"][0]["id"]
    resource = db_session.get(HealthcareResource, resource_id)
    resource.embedding = [0.0, 0.0]
    resource.embedding_model = "stale-model"
    resource.embedding_dim = 2
    db_session.commit()

    response = client.post(
        "/api/v1/recommendations",
        json={"query_text": "blood pressure", "top_k": 3},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text

    db_session.expire_all()
    refreshed = db_session.get(HealthcareResource, resource_id)
    assert refreshed.embedding_model == "hashing-v1-256"
    assert refreshed.embedding_dim == 256
    assert len(refreshed.embedding) == 256


def test_resource_list_limit_is_bounded(client: TestClient) -> None:
    response = client.get("/api/v1/resources", params={"limit": 500})
    assert response.status_code == 422


# --------------------------------------------------------------- engine API
def _engine_payload(**overrides):
    payload = {
        "query_embedding": [0.0, 0.0, 0.0],
        "candidates": [
            {"item_id": "b", "embedding": [0.0, 1.0, 0.0]},
            {"item_id": "a", "embedding": [1.0, 0.0, 0.0]},
        ],
        "top_k": 2,
        "backend": "python",
        "metric": "cosine",
    }
    payload.update(overrides)
    return payload


def test_engine_top_k_larger_than_candidates(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/engine/recommend",
        json=_engine_payload(query_embedding=[1.0, 0.0, 0.0], top_k=10),
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["num_candidates"] == 2
    assert len(data["recommendations"]) == 2


def test_engine_zero_vector_scores_and_tiebreak(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/engine/recommend", json=_engine_payload(), headers=auth_headers
    )
    assert response.status_code == 200, response.text
    recommendations = response.json()["recommendations"]
    assert [item["score"] for item in recommendations] == [0.0, 0.0]
    assert [item["item_id"] for item in recommendations] == ["a", "b"]


def test_engine_duplicate_candidate_ids(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    payload = _engine_payload(
        candidates=[
            {"item_id": "dup", "embedding": [1.0, 0.0, 0.0]},
            {"item_id": "dup", "embedding": [0.0, 1.0, 0.0]},
        ]
    )
    response = client.post(
        "/api/v1/engine/recommend", json=payload, headers=auth_headers
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    "overrides",
    [
        {"top_k": 0},
        {"top_k": -1},
        {"candidates": []},
        {"query_embedding": []},
    ],
)
def test_engine_request_validation(
    client: TestClient, auth_headers: dict[str, str], overrides: dict
) -> None:
    response = client.post(
        "/api/v1/engine/recommend",
        json=_engine_payload(**overrides),
        headers=auth_headers,
    )
    assert response.status_code == 422
