"""Embedding provider selection (cached once per process)."""

from __future__ import annotations

from functools import lru_cache

from recommendation_engine.embeddings import (
    EmbeddingProvider,
    HashingTextEmbedder,
    SentenceTransformerEmbedder,
)

from app.core.config import get_settings


@lru_cache
def get_embedder() -> EmbeddingProvider:
    settings = get_settings()
    provider = settings.embedding_provider.lower()
    if provider in {"sentence_transformers", "sentence-transformer", "st"}:
        return SentenceTransformerEmbedder(settings.embedding_model)
    return HashingTextEmbedder(dimension=settings.embedding_dimension)
