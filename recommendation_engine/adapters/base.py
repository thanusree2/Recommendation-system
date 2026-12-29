"""Domain adapter protocol.

An adapter's only job is to convert *domain records* into engine
``Candidate`` objects and to build a query text from domain context.  It must
not contain similarity math or touch the engine internals.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Protocol

from recommendation_engine.core.types import Candidate


class DomainAdapter(Protocol):
    name: str

    def to_candidates(
        self, records: Iterable[Mapping[str, Any]]
    ) -> list[Candidate]:
        ...

    def build_query_text(self, context: Mapping[str, Any]) -> str:
        ...
