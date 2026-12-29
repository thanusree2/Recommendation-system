"""Embedding provider contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable


class EmbeddingProvider(ABC):
    """Turns text into a fixed-length numeric vector."""

    model_name: str
    dimension: int

    @abstractmethod
    def embed(self, text: str) -> list[float]:
        raise NotImplementedError

    def embed_many(self, texts: Iterable[str]) -> list[list[float]]:
        return [self.embed(text) for text in texts]
