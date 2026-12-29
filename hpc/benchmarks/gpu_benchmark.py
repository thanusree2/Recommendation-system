"""Compare CPU and optional CUDA cosine top-k on identical data.

This harness is deliberately honest:

* CPU float64 is the reference.
* CPU float32 measures the accuracy/speed cost of lower precision.  It is a
  *proxy* for GPU precision, not a GPU measurement.
* CUDA float32/float64 rows are produced only when PyTorch can see a CUDA
  device.  If no GPU is available, a single ``unavailable`` row is written and
  no GPU timing is invented.

Run from the project root::

    .\\.venv\\Scripts\\python.exe -m hpc.benchmarks.gpu_benchmark --quick
    .\\.venv\\Scripts\\python.exe -m hpc.benchmarks.gpu_benchmark
    .\\.venv\\Scripts\\python.exe -m hpc.benchmarks.gpu_benchmark --no-gpu

Outputs::

    data/processed/gpu_benchmark.csv
    data/processed/gpu_benchmark_<timestamp>.csv
    data/processed/gpu_benchmark_meta.json

``--quick`` writes separate ``gpu_benchmark_quick*`` files so it does not
replace the canonical full-size artifact served by the API.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import platform
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
COLUMNS = [
    "device",
    "dtype",
    "n",
    "dim",
    "top_k",
    "h2d_ms",
    "score_ms",
    "topk_ms",
    "d2h_ms",
    "total_ms",
    "speedup_vs_cpu_f64",
    "topk_match",
    "topk_overlap",
    "max_abs_score_diff",
    "mean_abs_score_diff",
    "notes",
]


def make_dataset(n: int, dim: int, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    matrix = rng.normal(size=(n, dim)).astype(np.float64)
    query = rng.normal(size=dim).astype(np.float64)
    matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
    query /= np.linalg.norm(query)
    return matrix, query


def top_k_ids(scores: np.ndarray, k: int) -> np.ndarray:
    # Stable sorting keeps ties deterministic by original row index.
    return np.argsort(-scores, kind="stable")[:k]


def accuracy(reference_scores: np.ndarray, scores: np.ndarray, k: int) -> dict[str, Any]:
    reference_ids = top_k_ids(reference_scores, k)
    ids = top_k_ids(scores, k)
    overlap = len(set(reference_ids.tolist()) & set(ids.tolist()))
    difference = np.abs(scores - reference_scores)
    return {
        "topk_match": bool(np.array_equal(reference_ids, ids)),
        "topk_overlap": f"{overlap}/{k}",
        "max_abs_score_diff": float(difference.max()),
        "mean_abs_score_diff": float(difference.mean()),
    }


def bench_cpu(
    matrix: np.ndarray,
    query: np.ndarray,
    reference_scores: np.ndarray,
    *,
    dtype: np.dtype,
    top_k: int,
    repeats: int,
    notes: str,
) -> dict[str, Any]:
    x = matrix.astype(dtype, copy=False)
    q = query.astype(dtype, copy=False)
    timings: list[float] = []
    scores = np.empty(matrix.shape[0], dtype=dtype)

    for _ in range(repeats):
        started = time.perf_counter()
        scores = x @ q
        top_k_ids(scores, top_k)
        timings.append((time.perf_counter() - started) * 1000.0)

    metrics = accuracy(reference_scores, scores.astype(np.float64), top_k)
    return {
        "device": "cpu",
        "dtype": np.dtype(dtype).name,
        "total_ms": statistics.median(timings),
        **metrics,
        "notes": notes,
    }


def _load_torch():
    if importlib.util.find_spec("torch") is None:
        return None, "PyTorch is not installed"
    try:
        import torch
    except Exception as exc:  # pragma: no cover - environment dependent
        return None, f"PyTorch import failed: {exc}"
    if not torch.cuda.is_available():
        return None, "torch.cuda.is_available() is false"
    return torch, None


def bench_cuda(
    torch,
    matrix: np.ndarray,
    query: np.ndarray,
    reference_scores: np.ndarray,
    *,
    dtype,
    top_k: int,
    repeats: int,
    device: str,
) -> dict[str, Any]:
    x_host = matrix.astype(np.float32 if dtype == torch.float32 else np.float64)
    q_host = query.astype(np.float32 if dtype == torch.float32 else np.float64)
    reference_ids = top_k_ids(reference_scores, top_k)

    h2d: list[float] = []
    score_times: list[float] = []
    topk_times: list[float] = []
    d2h: list[float] = []
    totals: list[float] = []
    scores = None
    ids = None

    for _ in range(repeats + 1):  # one warm-up, then measured repeats
        started = time.perf_counter()
        torch.cuda.synchronize()
        x = torch.from_numpy(x_host).to(device)
        q = torch.from_numpy(q_host).to(device)
        torch.cuda.synchronize()
        transfer_in = (time.perf_counter() - started) * 1000.0

        torch.cuda.synchronize()
        score_started = time.perf_counter()
        scores_tensor = x @ q
        torch.cuda.synchronize()
        score_ms = (time.perf_counter() - score_started) * 1000.0

        torch.cuda.synchronize()
        topk_started = time.perf_counter()
        values, indices = torch.topk(scores_tensor, top_k)
        torch.cuda.synchronize()
        topk_ms = (time.perf_counter() - topk_started) * 1000.0

        torch.cuda.synchronize()
        out_started = time.perf_counter()
        scores = scores_tensor.detach().cpu().numpy()
        ids = indices.detach().cpu().numpy()
        del values
        torch.cuda.synchronize()
        transfer_out = (time.perf_counter() - out_started) * 1000.0

        if _ > 0:
            h2d.append(transfer_in)
            score_times.append(score_ms)
            topk_times.append(topk_ms)
            d2h.append(transfer_out)
            totals.append(transfer_in + score_ms + topk_ms + transfer_out)

    difference = np.abs(scores - reference_scores)
    overlap = len(set(ids.tolist()) & set(reference_ids.tolist()))
    return {
        "device": device,
        "dtype": str(dtype).replace("torch.", ""),
        "h2d_ms": statistics.median(h2d),
        "score_ms": statistics.median(score_times),
        "topk_ms": statistics.median(topk_times),
        "d2h_ms": statistics.median(d2h),
        "total_ms": statistics.median(totals),
        "topk_match": bool(np.array_equal(ids, reference_ids)),
        "topk_overlap": f"{overlap}/{top_k}",
        "max_abs_score_diff": float(difference.max()),
        "mean_abs_score_diff": float(difference.mean()),
        "notes": "CUDA measured on target device; floating-point precision differs from CPU float64.",
    }


def write_csv(
    rows: list[dict[str, Any]], timestamp: str, *, stem: str = "gpu_benchmark"
) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    latest = OUTPUT_DIR / f"{stem}.csv"
    stamped = OUTPUT_DIR / f"{stem}_{timestamp}.csv"
    for path in (latest, stamped):
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            for row in rows:
                writer.writerow({column: row.get(column, "") for column in COLUMNS})
    return latest


def print_rows(rows: list[dict[str, Any]]) -> None:
    print(
        f"{'device':<12}{'dtype':<10}{'total_ms':>12}{'speedup':>10}"
        f"{'match':>8}{'overlap':>10}{'max_diff':>12}"
    )
    for row in rows:
        total = row.get("total_ms")
        total_text = f"{total:.3f}" if isinstance(total, (int, float)) else "-"
        speedup = row.get("speedup_vs_cpu_f64")
        speedup_text = f"{speedup:.3f}" if isinstance(speedup, (int, float)) else "-"
        max_diff = row.get("max_abs_score_diff")
        max_diff_text = f"{max_diff:.3e}" if isinstance(max_diff, (int, float)) else "-"
        print(
            f"{row['device']:<12}{row['dtype']:<10}{total_text:>12}"
            f"{speedup_text:>10}{str(row.get('topk_match', '-')):>8}"
            f"{str(row.get('topk_overlap', '-')):>10}{max_diff_text:>12}"
        )
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="CPU vs CUDA cosine top-k benchmark")
    parser.add_argument("--n", type=int, default=100_000)
    parser.add_argument("--dim", type=int, default=128)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-gpu", action="store_true")
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()

    if args.quick:
        args.n = 20_000
        args.dim = 64
        args.repeats = 3

    if args.n <= 0 or args.dim <= 0 or args.top_k <= 0 or args.repeats <= 0:
        parser.error("n, dim, top-k and repeats must be positive")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    matrix, query = make_dataset(args.n, args.dim, args.seed)
    reference_scores = matrix @ query
    torch = None
    gpu_error = "disabled with --no-gpu" if args.no_gpu else None
    if not args.no_gpu:
        torch, gpu_error = _load_torch()

    print(
        f"Hardware: {platform.processor() or platform.machine()}, "
        f"{np.__version__} NumPy, PyTorch: "
        f"{getattr(torch, '__version__', 'not available')}"
    )
    if torch is not None:
        print(f"CUDA device: {torch.cuda.get_device_name(0)}")
    else:
        print(f"GPU rows: unavailable ({gpu_error})")

    rows = [
        bench_cpu(
            matrix,
            query,
            reference_scores,
            dtype=np.dtype(np.float64),
            top_k=args.top_k,
            repeats=args.repeats,
            notes="CPU float64 reference",
        ),
        bench_cpu(
            matrix,
            query,
            reference_scores,
            dtype=np.dtype(np.float32),
            top_k=args.top_k,
            repeats=args.repeats,
            notes="CPU float32 precision proxy, not a GPU measurement",
        ),
    ]

    if torch is not None:
        for dtype in (torch.float32, torch.float64):
            rows.append(
                bench_cuda(
                    torch,
                    matrix,
                    query,
                    reference_scores,
                    dtype=dtype,
                    top_k=args.top_k,
                    repeats=args.repeats,
                    device="cuda",
                )
            )
    else:
        rows.append(
            {
                "device": "cuda",
                "dtype": "unavailable",
                "n": args.n,
                "dim": args.dim,
                "top_k": args.top_k,
                "notes": gpu_error or "CUDA unavailable",
            }
        )

    baseline = rows[0]["total_ms"]
    for row in rows:
        row.setdefault("n", args.n)
        row.setdefault("dim", args.dim)
        row.setdefault("top_k", args.top_k)
        total = row.get("total_ms")
        row["speedup_vs_cpu_f64"] = (
            baseline / total if isinstance(total, (int, float)) and total > 0 else None
        )

    print_rows(rows)
    stem = "gpu_benchmark_quick" if args.quick else "gpu_benchmark"
    path = write_csv(rows, timestamp, stem=stem)
    meta = {
        "timestamp": timestamp,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "torch": getattr(torch, "__version__", None),
        "cuda_available": torch is not None,
        "cuda_version": getattr(getattr(torch, "version", None), "cuda", None),
        "gpu_name": torch.cuda.get_device_name(0) if torch is not None else None,
        "dataset": {
            "n": args.n,
            "dim": args.dim,
            "top_k": args.top_k,
            "repeats": args.repeats,
            "seed": args.seed,
        },
        "method": (
            "Normalized matrix @ query; stable top-k. CPU time includes score "
            "plus top-k. CUDA time includes H2D transfer, score, top-k and D2H."
        ),
    }
    meta_path = OUTPUT_DIR / f"{stem}_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"CSV written: {path}")
    print(f"Meta written: {meta_path}")


if __name__ == "__main__":
    main()
