"""Engine-specific exceptions.

They are intentionally independent of any web framework so the engine can be
used from scripts, notebooks, tests or a server.
"""

from __future__ import annotations


class EngineError(Exception):
    """Base class for all recommendation-engine errors."""


class ValidationError(EngineError):
    """Raised when engine input violates the documented contract."""


class InvalidEmbeddingError(ValidationError):
    """An embedding is missing, empty, non-numeric, NaN or infinite."""


class DimensionMismatchError(ValidationError):
    """Query and candidate embeddings do not share the same dimension."""


class DuplicateCandidateError(ValidationError):
    """Two candidates share the same item_id."""


class EngineExecutionError(EngineError):
    """A native backend failed while executing."""


class EngineUnavailableError(EngineError):
    """A requested backend (e.g. compiled C++) is not available."""
