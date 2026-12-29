"""Optional PyTorch CUDA backend.

This backend is deliberately optional.  The base installation does not require
PyTorch, so importing the package stays lightweight.  On a CUDA machine with a
CUDA-enabled PyTorch wheel installed, ``recommend`` runs the cosine/dot scoring
and top-k selection on the GPU.  On a CPU-only machine it raises
``EngineUnavailableError``; it never claims GPU execution.

Install on a GPU node only:

    pip install torch --index-url https://download.pytorch.org/whl/cuXXX

The backend uses float32 by default because that is the practical GPU precision
for this workload.  Scores can differ from CPU float64 by a small amount; the
HPC harness in ``hpc/benchmarks/gpu_benchmark.py`` measures that difference.
"""

from __future__ import annotations

import math
import time
from collections.abc import Iterable, Mapping
from typing import Any

import numpy as np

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
from recommendation_engine.core.validation import prepare_input, validate_config
from recommendation_engine.interfaces.engine import BaseRecommendationEngine


class CudaEngine(BaseRecommendationEngine):
    name = "cuda"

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
        num_candidates = len(prepared.ids)
        if num_candidates == 0 or cfg.top_k == 0:
            return self._empty_result(
                started, prepared.dimension, num_candidates, query_id
            )

        try:
            import torch
            import torch.nn.functional as torch_functional
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise EngineUnavailableError(
                "CUDA backend requires PyTorch. Install a CUDA-enabled wheel on "
                "a GPU node; use 'numpy' for CPU execution."
            ) from exc

        if not torch.cuda.is_available():  # pragma: no cover - environment dependent
            raise EngineUnavailableError(
                "CUDA backend requires an NVIDIA GPU visible to PyTorch "
                "(torch.cuda.is_available() is false). Use 'numpy' or 'cpp_omp_simd'."
            )

        device = torch.device("cuda")
        matrix_np = np.ascontiguousarray(
            np.asarray(prepared.embeddings, dtype=np.float32)
        )
        query_np = np.ascontiguousarray(
            np.asarray(prepared.query, dtype=np.float32)
        )

        try:
            torch.cuda.synchronize()
            h2d_started = time.perf_counter()
            matrix = torch.as_tensor(matrix_np, dtype=torch.float32, device=device)
            query = torch.as_tensor(query_np, dtype=torch.float32, device=device)
            torch.cuda.synchronize()
            h2d_ms = (time.perf_counter() - h2d_started) * 1000.0

            torch.cuda.synchronize()
            compute_started = time.perf_counter()
            with torch.no_grad():
                if cfg.metric == "cosine":
                    matrix = torch_functional.normalize(matrix, p=2, dim=1)
                    query = torch_functional.normalize(query, p=2, dim=0)
                scores = matrix @ query
                if cfg.min_score is not None:
                    scores = torch.where(
                        scores >= cfg.min_score,
                        scores,
                        torch.full_like(scores, float("-inf")),
                    )
                k = min(cfg.top_k, num_candidates)
                values, indices = torch.topk(scores, k)
            torch.cuda.synchronize()
            compute_ms = (time.perf_counter() - compute_started) * 1000.0

            d2h_started = time.perf_counter()
            score_values = values.detach().cpu().numpy()
            score_indices = indices.detach().cpu().numpy()
            torch.cuda.synchronize()
            d2h_ms = (time.perf_counter() - d2h_started) * 1000.0
        except RuntimeError as exc:  # pragma: no cover - requires CUDA
            raise EngineExecutionError(f"CUDA execution failed: {exc}") from exc

        ranked: list[tuple[float, str, dict[str, Any]]] = []
        for score, index in zip(score_values.tolist(), score_indices.tolist()):
            if not math.isfinite(score):
                continue
            item_index = int(index)
            item_id = prepared.ids[item_index]
            ranked.append((float(score), item_id, prepared.metadata[item_index]))
        ranked.sort(key=lambda entry: (-entry[0], entry[1]))

        recommendations = [
            Recommendation(item_id=item_id, score=score, metadata=metadata)
            for score, item_id, metadata in ranked[: cfg.top_k]
        ]
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return EngineResult(
            query_id=query_id,
            backend=self.name,
            recommendations=recommendations,
            dimension=prepared.dimension,
            num_candidates=num_candidates,
            elapsed_ms=elapsed_ms,
            diagnostics={
                "mode": "cuda_torch",
                "precision": "float32",
                "device": str(device),
                "gpu_name": torch.cuda.get_device_name(0),
                "torch_version": torch.__version__,
                "h2d_ms": h2d_ms,
                "compute_ms": compute_ms,
                "d2h_ms": d2h_ms,
            },
        )

    def _empty_result(
        self,
        started: float,
        dimension: int,
        num_candidates: int,
        query_id: str | None,
    ) -> EngineResult:
        return EngineResult(
            query_id=query_id,
            backend=self.name,
            recommendations=[],
            dimension=dimension,
            num_candidates=num_candidates,
            elapsed_ms=(time.perf_counter() - started) * 1000.0,
        )
