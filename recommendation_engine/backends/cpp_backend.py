"""Python wrappers around the native C++ engine.

One binary implements four modes:

===========  =====================================================
mode          meaning
===========  =====================================================
0             sequential (one thread)
1             OpenMP parallel over candidates
2             SIMD inner dot/magnitude loops (``#pragma omp simd``)
3             OpenMP parallel + SIMD inner loops
===========  =====================================================

Each mode is exposed as its own backend so the application can choose one by
name (``cpp``, ``cpp_omp``, ``cpp_simd``, ``cpp_omp_simd``) without touching
business logic.  All modes return the same ``EngineResult``.

The request is serialized into the compact binary protocol in
``cpp/recommend.cpp``; the native process reports its internal compute time on
stderr, which we surface in ``EngineResult.diagnostics`` (useful for benchmarks
because it excludes Python/subprocess overhead).
"""

from __future__ import annotations

import struct
import subprocess
import time
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from recommendation_engine.core.exceptions import (
    EngineExecutionError,
    EngineUnavailableError,
)
from recommendation_engine.core.types import (
    Candidate,
    EngineConfig,
    EngineResult,
    Recommendation,
)
from recommendation_engine.core.validation import (
    PreparedInput,
    prepare_input,
    validate_config,
)
from recommendation_engine.interfaces.engine import BaseRecommendationEngine

# dim, n, top_k, metric, has_min, mode, threads, repeat, min_score
_HEADER = struct.Struct("<iiiiiiiid")


class CppSequentialEngine(BaseRecommendationEngine):
    name = "cpp"
    mode = 0

    def __init__(
        self,
        binary_path: str | Path | None = None,
        *,
        auto_build: bool = True,
        timeout_seconds: float = 300.0,
        mode: int | None = None,
        threads: int = 0,
        repeat: int = 1,
    ) -> None:
        self._binary_path = Path(binary_path) if binary_path else None
        self._auto_build = auto_build
        self._timeout_seconds = timeout_seconds
        self._resolved_binary: Path | None = None
        self.mode = self.mode if mode is None else mode
        self.threads = max(0, threads)
        self.repeat = max(1, repeat)
        if self.mode not in (0, 1, 2, 3):
            raise ValueError("mode must be 0 (seq), 1 (omp), 2 (simd) or 3 (omp+simd)")

    def _resolve_binary(self) -> Path:
        if self._resolved_binary and self._resolved_binary.exists():
            return self._resolved_binary

        from recommendation_engine.cpp.build import build_engine, default_output

        candidate = self._binary_path or default_output()
        if not candidate.exists():
            if not self._auto_build:
                raise EngineUnavailableError(
                    f"C++ backend executable not found at {candidate}. "
                    "Build it with: python -m recommendation_engine.cpp.build"
                )
            try:
                candidate = build_engine()
            except Exception as exc:  # noqa: BLE001 - surface any build failure
                raise EngineUnavailableError(
                    f"C++ backend is unavailable: {exc}"
                ) from exc

        self._resolved_binary = candidate
        return candidate

    def recommend(
        self,
        query_embedding: Any,
        candidates: Iterable[Candidate | Mapping[str, Any]],
        *,
        top_k: int | None = None,
        config: EngineConfig | None = None,
        query_id: str | None = None,
    ) -> EngineResult:
        started = time.perf_counter()
        cfg = validate_config(config, top_k)
        prepared = prepare_input(
            query_embedding,
            candidates,
            query_id=query_id,
            exclude_ids=cfg.exclude_ids,
        )

        binary = self._resolve_binary()
        payload = self._encode(prepared, cfg)

        try:
            process = subprocess.run(
                [str(binary)],
                input=payload,
                capture_output=True,
                timeout=self._timeout_seconds,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise EngineExecutionError(f"Failed to execute C++ backend: {exc}") from exc

        if process.returncode != 0:
            stderr = process.stderr.decode("utf-8", errors="replace").strip()
            raise EngineExecutionError(
                stderr or f"C++ backend exited with code {process.returncode}"
            )

        recommendations = self._decode(process.stdout, prepared)
        diagnostics = self._parse_diagnostics(process.stderr)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return EngineResult(
            query_id=query_id,
            backend=self.name,
            recommendations=recommendations,
            dimension=prepared.dimension,
            num_candidates=len(prepared.ids),
            elapsed_ms=elapsed_ms,
            diagnostics=diagnostics,
        )

    def _encode(self, prepared: PreparedInput, cfg: EngineConfig) -> bytes:
        dimension = prepared.dimension
        metric_code = 0 if cfg.metric == "cosine" else 1
        has_min_score = 1 if cfg.min_score is not None else 0
        min_score = float(cfg.min_score) if cfg.min_score is not None else 0.0

        parts: list[bytes] = [
            _HEADER.pack(
                dimension,
                len(prepared.ids),
                cfg.top_k,
                metric_code,
                has_min_score,
                self.mode,
                self.threads,
                self.repeat,
                min_score,
            ),
            struct.pack(f"<{dimension}d", *prepared.query),
        ]

        for item_id, embedding in zip(prepared.ids, prepared.embeddings):
            id_bytes = item_id.encode("utf-8")
            parts.append(struct.pack("<i", len(id_bytes)))
            parts.append(id_bytes)
            parts.append(struct.pack(f"<{dimension}d", *embedding))

        return b"".join(parts)

    @staticmethod
    def _parse_diagnostics(stderr: bytes) -> dict[str, Any]:
        diagnostics: dict[str, Any] = {}
        for line in stderr.decode("utf-8", errors="replace").splitlines():
            parts = line.strip().split()
            if len(parts) != 2:
                continue
            key, value = parts
            try:
                if key == "COMPUTE_MS":
                    diagnostics["compute_ms"] = float(value)
                elif key in {"THREADS", "MODE"}:
                    diagnostics[key.lower()] = int(value)
            except ValueError:
                continue
        return diagnostics

    @staticmethod
    def _decode(data: bytes, prepared: PreparedInput) -> list[Recommendation]:
        offset = 0
        buffer_length = len(data)

        def read(fmt: str) -> tuple[Any, ...]:
            nonlocal offset
            size = struct.calcsize(fmt)
            if offset + size > buffer_length:
                raise EngineExecutionError("C++ backend returned truncated output")
            values = struct.unpack_from(fmt, data, offset)
            offset += size
            return values

        (count,) = read("<i")
        if count < 0 or count > len(prepared.ids):
            raise EngineExecutionError(
                f"C++ backend returned an invalid result count: {count}"
            )

        metadata_by_id = {
            item_id: metadata
            for item_id, metadata in zip(prepared.ids, prepared.metadata)
        }

        recommendations: list[Recommendation] = []
        for _ in range(count):
            (score,) = read("<d")
            (id_length,) = read("<i")
            if id_length < 0 or offset + id_length > buffer_length:
                raise EngineExecutionError("C++ backend returned an invalid id length")
            item_id = data[offset : offset + id_length].decode("utf-8")
            offset += id_length
            recommendations.append(
                Recommendation(
                    item_id=item_id,
                    score=float(score),
                    metadata=metadata_by_id.get(item_id, {}),
                )
            )
        return recommendations


class CppOpenMPEngine(CppSequentialEngine):
    name = "cpp_omp"
    mode = 1


class CppSIMDEngine(CppSequentialEngine):
    name = "cpp_simd"
    mode = 2


class CppOpenMPSIMDEngine(CppSequentialEngine):
    name = "cpp_omp_simd"
    mode = 3
