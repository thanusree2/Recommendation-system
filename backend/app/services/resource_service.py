"""Healthcare resource search, embedding, and recommendations."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload
from recommendation_engine import EngineConfig, get_engine
from recommendation_engine.adapters import HealthcareAdapter
from recommendation_engine.core.exceptions import EngineError

from app.models.assessment import RecommendationLog
from app.models.resource import HealthcareResource
from app.core.exceptions import ValidationError
from app.services.embedding_service import get_embedder
from app.services.engine_service import EngineService

SAFETY_NOTE = (
    "These are relevance-ranked educational and directory resources, not a "
    "medical diagnosis. For urgent symptoms seek emergency care immediately."
)


def _like_pattern(value: str) -> str:
    """Escape SQL LIKE wildcards so user input matches literally."""
    escaped = (
        value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    )
    return f"%{escaped}%"


class ResourceService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.embedder = get_embedder()
        self.engine = EngineService()
        self.adapter = HealthcareAdapter()

    # ---------------------------------------------------------------- search
    def list_resources(
        self,
        *,
        resource_type: str | None = None,
        query: str | None = None,
        city: str | None = None,
        language: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[HealthcareResource]:
        stmt = (
            select(HealthcareResource)
            .options(joinedload(HealthcareResource.source))
            .where(HealthcareResource.is_active.is_(True))
        )
        if resource_type:
            stmt = stmt.where(HealthcareResource.resource_type == resource_type)
        if language:
            stmt = stmt.where(HealthcareResource.language == language)
        if city:
            stmt = stmt.where(
                HealthcareResource.city.ilike(_like_pattern(city), escape="\\")
            )
        if query:
            like = _like_pattern(query)
            stmt = stmt.where(
                HealthcareResource.title.ilike(like, escape="\\")
                | HealthcareResource.summary.ilike(like, escape="\\")
                | HealthcareResource.body.ilike(like, escape="\\")
            )
        stmt = stmt.order_by(HealthcareResource.id).limit(limit).offset(offset)
        return list(self.db.execute(stmt).scalars().all())

    def get_resource(self, resource_id: int) -> HealthcareResource | None:
        stmt = (
            select(HealthcareResource)
            .options(joinedload(HealthcareResource.source))
            .where(
                HealthcareResource.id == resource_id,
                HealthcareResource.is_active.is_(True),
            )
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def type_counts(self) -> dict[str, int]:
        stmt = (
            select(HealthcareResource.resource_type, func.count())
            .where(HealthcareResource.is_active.is_(True))
            .group_by(HealthcareResource.resource_type)
        )
        return {row[0]: int(row[1]) for row in self.db.execute(stmt)}

    # ------------------------------------------------------------- embeddings
    def ensure_embeddings(self, resources: list[HealthcareResource]) -> int:
        updated = 0
        for resource in resources:
            if (
                resource.embedding is None
                or resource.embedding_model != self.embedder.model_name
                or resource.embedding_dim != self.embedder.dimension
            ):
                resource.embedding = self.embedder.embed(resource.to_candidate_text())
                resource.embedding_model = self.embedder.model_name
                resource.embedding_dim = self.embedder.dimension
                updated += 1
        if updated:
            self.db.commit()
        return updated

    # ----------------------------------------------------------- recommend
    def recommend(
        self,
        *,
        user_id: int | None,
        query_text: str,
        resource_type: str | None = None,
        top_k: int = 5,
        backend: str = "numpy",
        metric: str = "cosine",
    ) -> dict[str, Any]:
        resources, candidates, query_embedding = self._prepare_query(
            query_text=query_text, resource_type=resource_type
        )
        result, fallback = self.engine.run(
            query_embedding=query_embedding,
            candidates=candidates,
            top_k=top_k,
            backend=backend,
            metric=metric,
            query_id=None,
        )

        by_id = {resource.id: resource for resource in resources}
        items = self._map_items(result, by_id, query_text)

        if user_id is not None:
            self.db.add(
                RecommendationLog(
                    user_id=user_id,
                    query_text=query_text,
                    backend=result.backend,
                    resource_type=resource_type,
                    results=items,
                )
            )
            self.db.commit()

        return self._result_payload(
            query_text=query_text,
            result=result,
            requested_backend=backend,
            fallback=fallback,
            metric=metric,
            items=items,
        )

    def compare(
        self,
        *,
        query_text: str,
        resource_type: str | None = None,
        top_k: int = 5,
        metric: str = "cosine",
    ) -> dict[str, Any]:
        """Run the same catalog ranking on CPU and CUDA.

        The response exposes real engine timings only. On a CPU-only host the
        GPU side is ``None`` with an explanatory message.
        """
        resources, candidates, query_embedding = self._prepare_query(
            query_text=query_text, resource_type=resource_type
        )
        by_id = {resource.id: resource for resource in resources}
        config = EngineConfig(metric=metric, top_k=top_k)

        try:
            cpu_result = get_engine("numpy").recommend(
                query_embedding,
                candidates,
                top_k=top_k,
                config=config,
            )
        except EngineError as exc:
            raise ValidationError(str(exc)) from exc

        cpu_items = self._map_items(cpu_result, by_id, query_text)
        cpu = self._result_payload(
            query_text=query_text,
            result=cpu_result,
            requested_backend="numpy",
            fallback=False,
            metric=metric,
            items=cpu_items,
        )

        try:
            gpu_result = get_engine("cuda").recommend(
                query_embedding,
                candidates,
                top_k=top_k,
                config=config,
            )
        except EngineError as exc:
            return {
                "query": query_text,
                "gpu_available": False,
                "requested_gpu_backend": "cuda",
                "topk_match": None,
                "message": str(exc),
                "cpu": cpu,
                "gpu": None,
                "safety_note": SAFETY_NOTE,
            }

        gpu_items = self._map_items(gpu_result, by_id, query_text)
        gpu = self._result_payload(
            query_text=query_text,
            result=gpu_result,
            requested_backend="cuda",
            fallback=False,
            metric=metric,
            items=gpu_items,
        )
        cpu_ids = [item["resource_id"] for item in cpu_items]
        gpu_ids = [item["resource_id"] for item in gpu_items]
        return {
            "query": query_text,
            "gpu_available": True,
            "requested_gpu_backend": "cuda",
            "topk_match": gpu_ids == cpu_ids,
            "message": "CUDA executed on the target GPU.",
            "cpu": cpu,
            "gpu": gpu,
            "safety_note": SAFETY_NOTE,
        }

    def _prepare_query(
        self, *, query_text: str, resource_type: str | None
    ) -> tuple[list[HealthcareResource], list[Any], list[float]]:
        resources = self.list_resources(resource_type=resource_type, limit=1000)
        self.ensure_embeddings(resources)
        records = [
            {
                "id": resource.id,
                "embedding": resource.embedding,
                "resource_type": resource.resource_type,
                "title": resource.title,
                "summary": resource.summary,
                "specialty": resource.specialty,
                "website": resource.website,
                "language": resource.language,
                "provenance_status": resource.provenance_status,
                "source_name": resource.source.name if resource.source else None,
            }
            for resource in resources
        ]
        candidates = self.adapter.to_candidates(records)
        query_embedding = self.embedder.embed(query_text)
        return resources, candidates, query_embedding

    def _map_items(
        self,
        result: Any,
        by_id: dict[int, HealthcareResource],
        query_text: str,
    ) -> list[dict[str, Any]]:
        items = []
        for rec in result.recommendations:
            resource = by_id.get(int(rec.item_id))
            if resource is None:
                continue
            items.append(
                {
                    "resource_id": resource.id,
                    "title": resource.title,
                    "resource_type": resource.resource_type,
                    "summary": resource.summary,
                    "specialty": resource.specialty,
                    "website": resource.website,
                    "booking_url": resource.booking_url,
                    "source_name": resource.source.name if resource.source else None,
                    "provenance_status": resource.provenance_status,
                    "language": resource.language,
                    "score": rec.score,
                    "why": self._explain(query_text, resource),
                }
            )
        return items

    @staticmethod
    def _result_payload(
        *,
        query_text: str,
        result: Any,
        requested_backend: str,
        fallback: bool,
        metric: str,
        items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return {
            "query": query_text,
            "backend": result.backend,
            "requested_backend": requested_backend,
            "fallback_used": fallback,
            "metric": metric,
            "count": len(items),
            "items": items,
            "safety_note": SAFETY_NOTE,
            "elapsed_ms": result.elapsed_ms,
            "diagnostics": result.diagnostics,
        }

    @staticmethod
    def _explain(query_text: str, resource: HealthcareResource) -> str:
        shared = sorted(
            {token.lower() for token in query_text.split()}
            & {
                token.lower()
                for token in f"{resource.title} {resource.summary or ''} {resource.specialty or ''}".split()
            }
        )
        if shared:
            return f"Matches your query on: {', '.join(shared[:5])}"
        return f"Related {resource.resource_type} resource for your query"
