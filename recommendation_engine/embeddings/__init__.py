"""Text embedding providers (engine-side, domain-independent)."""

from recommendation_engine.embeddings.base import EmbeddingProvider
from recommendation_engine.embeddings.hashing import HashingTextEmbedder
from recommendation_engine.embeddings.sentence_transformer import (
    SentenceTransformerEmbedder,
)

__all__ = [
    "EmbeddingProvider",
    "HashingTextEmbedder",
    "SentenceTransformerEmbedder",
]
