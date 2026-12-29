"""Deterministic, dependency-free text embeddings.

This is a hashing / feature-hashing embedder (a.k.a. the "hashing trick"):

* tokenize text into words and word bigrams,
* hash each feature into one of ``dimension`` buckets with a sign,
* L2-normalize the resulting vector.

It requires no model download, no GPU, no PyTorch, and produces the same
vector for the same text on every machine/run.  It is weaker than a trained
sentence-transformer model, but it lets the whole platform run offline and
provides a stable baseline for the recommendation engine.  Swap in
``SentenceTransformerEmbedder`` when a real model is available.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Iterable

from recommendation_engine.embeddings.base import EmbeddingProvider

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class HashingTextEmbedder(EmbeddingProvider):
    def __init__(self, dimension: int = 256) -> None:
        if dimension < 8:
            raise ValueError("dimension must be >= 8")
        self.dimension = dimension
        self.model_name = f"hashing-v1-{dimension}"

    @staticmethod
    def _features(text: str) -> list[str]:
        tokens = _TOKEN_RE.findall(text.lower())
        bigrams = [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])]
        return tokens + bigrams

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for feature in self._features(text):
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % self.dimension
            sign = 1.0 if digest[4] & 1 else -1.0
            vector[index] += sign

        norm = math.sqrt(math.fsum(value * value for value in vector))
        if norm > 0.0:
            vector = [value / norm for value in vector]
        return vector

    def embed_many(self, texts: Iterable[str]) -> list[list[float]]:
        return [self.embed(text) for text in texts]
