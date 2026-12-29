"""Optional Sentence-Transformer embedding provider.

Importing this module is safe even when ``sentence-transformers`` is not
installed; the dependency is only required when the class is constructed.
This keeps the default installation lightweight and CPU-only.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from recommendation_engine.embeddings.base import EmbeddingProvider


class SentenceTransformerEmbedder(EmbeddingProvider):
    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise ImportError(
                "sentence-transformers is not installed. "
                "Install it with: pip install sentence-transformers"
            ) from exc

        self._model: Any = SentenceTransformer(model_name)
        self.dimension = int(self._model.get_sentence_embedding_dimension())
        self.model_name = f"sentence-transformers/{model_name}"

    def embed(self, text: str) -> list[float]:
        vector = self._model.encode(text, normalize_embeddings=True)
        return [float(value) for value in vector]

    def embed_many(self, texts: Iterable[str]) -> list[list[float]]:
        vectors = self._model.encode(
            list(texts), normalize_embeddings=True, batch_size=32
        )
        return [[float(value) for value in vector] for vector in vectors]
