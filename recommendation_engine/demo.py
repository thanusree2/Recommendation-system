"""Small end-to-end demo of the standalone engine.

Run from the project root::

    .\\.venv\\Scripts\\python.exe -m recommendation_engine.demo

The same query/candidates are sent to every CPU backend.  Notice that the
engine knows nothing about healthcare, products or websites — it only sees
numeric embeddings.  Any domain supplies its own adapter/embeddings.
"""

from __future__ import annotations

from recommendation_engine import (
    Candidate,
    EngineConfig,
    available_backends,
    get_engine,
)

QUERY_EMBEDDING = [0.2, 0.4, 0.7]

CANDIDATES = [
    Candidate("item_001", [0.30, 0.50, 0.60], {"type": "example"}),
    Candidate("item_002", [0.10, 0.90, 0.20], {"type": "example"}),
    Candidate("item_003", [0.25, 0.45, 0.72], {"type": "example"}),
    Candidate("item_004", [0.80, 0.10, 0.10], {"type": "example"}),
    Candidate("item_005", [0.20, 0.40, 0.70], {"type": "example"}),
]


def main() -> None:
    print(f"Available backends: {', '.join(available_backends())}")
    print(f"Query embedding: {QUERY_EMBEDDING}")
    print(f"Candidates: {len(CANDIDATES)}")

    for backend_name in ("python", "numpy", "cpp"):
        try:
            engine = get_engine(backend_name)
            result = engine.recommend(
                QUERY_EMBEDDING,
                CANDIDATES,
                top_k=3,
                config=EngineConfig(metric="cosine", batch_size=2),
                query_id="user_001",
            )
        except Exception as exc:  # noqa: BLE001 - demo should keep going
            print(f"\n[{backend_name}] unavailable: {exc}")
            continue

        print(f"\n[{result.backend}] {result.elapsed_ms:.3f} ms "
              f"(dim={result.dimension}, candidates={result.num_candidates})")
        for rank, rec in enumerate(result.recommendations, start=1):
            print(f"  {rank}. {rec.item_id:<10} score={rec.score:+.6f} "
                  f"metadata={rec.metadata}")


if __name__ == "__main__":
    main()
