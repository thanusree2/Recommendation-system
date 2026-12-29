"""Read the latest CPU/GPU benchmark artifacts for API clients.

The benchmark writer is ``hpc/benchmarks/gpu_benchmark.py``.  This service only
reads its CSV/JSON output; it never invents missing GPU numbers.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "processed"


def _float(value: str | None) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _int(value: str | None) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _bool(value: str | None) -> bool | None:
    if value is None or value == "":
        return None
    return value.strip().lower() == "true"


class PerformanceService:
    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or DEFAULT_DATA_DIR
        self.csv_path = self.data_dir / "gpu_benchmark.csv"
        self.meta_path = self.data_dir / "gpu_benchmark_meta.json"

    def latest(self) -> dict[str, Any]:
        if not self.csv_path.exists():
            return {
                "available": False,
                "gpu_available": False,
                "message": (
                    "No benchmark results yet. Run "
                    "`python -m hpc.benchmarks.gpu_benchmark` first."
                ),
            }
        try:
            with self.csv_path.open(newline="", encoding="utf-8") as handle:
                rows = [
                    {
                        "device": row.get("device") or "unknown",
                        "dtype": row.get("dtype") or "unknown",
                        "n": _int(row.get("n")),
                        "dim": _int(row.get("dim")),
                        "top_k": _int(row.get("top_k")),
                        "h2d_ms": _float(row.get("h2d_ms")),
                        "score_ms": _float(row.get("score_ms")),
                        "topk_ms": _float(row.get("topk_ms")),
                        "d2h_ms": _float(row.get("d2h_ms")),
                        "total_ms": _float(row.get("total_ms")),
                        "speedup_vs_cpu_f64": _float(
                            row.get("speedup_vs_cpu_f64")
                        ),
                        "topk_match": _bool(row.get("topk_match")),
                        "topk_overlap": row.get("topk_overlap") or None,
                        "max_abs_score_diff": _float(
                            row.get("max_abs_score_diff")
                        ),
                        "mean_abs_score_diff": _float(
                            row.get("mean_abs_score_diff")
                        ),
                        "notes": row.get("notes") or None,
                    }
                    for row in csv.DictReader(handle)
                ]
        except (OSError, csv.Error) as exc:
            return {
                "available": False,
                "gpu_available": False,
                "message": f"Could not read benchmark CSV: {exc}",
            }

        meta: dict[str, Any] = {}
        if self.meta_path.exists():
            try:
                meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                meta = {}

        gpu_available = any(
            row["device"] == "cuda"
            and row["dtype"] != "unavailable"
            and row["total_ms"] is not None
            for row in rows
        )
        message = None
        if not gpu_available:
            message = (
                "CPU results are measured; CUDA is not available on this "
                "machine. Run the benchmark on a CUDA node for GPU rows."
            )
        return {
            "available": True,
            "gpu_available": gpu_available,
            "generated_at": meta.get("timestamp"),
            "dataset": meta.get("dataset", {}),
            "environment": {
                "platform": meta.get("platform"),
                "processor": meta.get("processor"),
                "python": meta.get("python"),
                "numpy": meta.get("numpy"),
                "torch": meta.get("torch"),
                "cuda_version": meta.get("cuda_version"),
                "gpu_name": meta.get("gpu_name"),
            },
            "rows": rows,
            "message": message,
        }
