"""Benchmark the CPU backends and write a CSV report.

Two complementary experiments:

1. ``synthetic_cpp`` — the C++ benchmark binary generates data in-process and
   times only the scoring kernel (no Python subprocess/IPC). This isolates the
   algorithm so OpenMP/SIMD speedups are meaningful.
2. ``end_to_end`` — Python/NumPy/C++ run through the public engine API on the
   same dataset. For C++ this includes serialization + process startup, which
   we report honestly alongside the native compute time.

Run from the project root::

    .\\.venv\\Scripts\\python.exe -m recommendation_engine.benchmarks.runner
    .\\.venv\\Scripts\\python.exe -m recommendation_engine.benchmarks.runner --quick
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from recommendation_engine import Candidate, get_engine
from recommendation_engine.backends.cpp_backend import (
    CppOpenMPEngine,
    CppSequentialEngine,
)
from recommendation_engine.cpp.build import (
    benchmark_output,
    build_benchmark,
    find_compiler,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"


def run_synthetic_cpp(n: int, dim: int, repeats: int, max_threads: int) -> list[dict]:
    binary = build_benchmark()
    process = subprocess.run(
        [str(binary), str(n), str(dim), str(repeats), str(max_threads)],
        capture_output=True,
        text=True,
        timeout=900,
    )
    if process.returncode != 0:
        raise RuntimeError(f"benchmark binary failed: {process.stderr}")

    rows: list[dict] = []
    for line in process.stdout.splitlines():
        parts = line.strip().split(",")
        if len(parts) != 6:
            continue
        mode, threads, nn, dd, ms, _checksum = parts
        rows.append(
            {
                "mode": mode,
                "threads": int(threads),
                "n": int(nn),
                "dim": int(dd),
                "compute_ms": float(ms),
            }
        )

    if not rows:
        raise RuntimeError("benchmark produced no rows")

    baseline = next(r for r in rows if r["mode"] == "seq")["compute_ms"]
    for row in rows:
        speedup = baseline / row["compute_ms"] if row["compute_ms"] > 0 else float("inf")
        row["speedup_vs_seq"] = speedup
        row["efficiency"] = (
            speedup / row["threads"]
            if row["mode"] in {"omp", "omp_simd"} and row["threads"] > 0
            else None
        )
    return rows


def make_dataset(n: int, dim: int, seed: int = 42) -> tuple[list[float], list[Candidate]]:
    rng = np.random.default_rng(seed)
    matrix = rng.normal(size=(n, dim))
    candidates = [
        Candidate(f"item_{i:06d}", row) for i, row in enumerate(matrix.tolist())
    ]
    query = rng.normal(size=dim).tolist()
    return query, candidates


def timed_call(engine, query, candidates, top_k: int, repeats: int):
    times: list[float] = []
    result = None
    for _ in range(repeats):
        started = time.perf_counter()
        result = engine.recommend(query, candidates, top_k=top_k)
        times.append((time.perf_counter() - started) * 1000.0)
    return statistics.median(times), result


def run_end_to_end(n: int, dim: int, top_k: int, repeats: int, max_threads: int):
    query, candidates = make_dataset(n, dim)
    rows: list[dict] = []
    reference_ids: list[str] | None = None

    backends = [
        ("python", lambda: get_engine("python")),
        ("numpy", lambda: get_engine("numpy")),
        ("cpp", lambda: CppSequentialEngine()),
        ("cpp_omp", lambda: CppOpenMPEngine(threads=max_threads)),
    ]

    baseline_ms: float | None = None
    for name, factory in backends:
        engine = factory()
        wall_ms, result = timed_call(engine, query, candidates, top_k, repeats)
        if baseline_ms is None:
            baseline_ms = wall_ms
        ids = [rec.item_id for rec in result.recommendations]
        if reference_ids is None:
            reference_ids = ids
        rows.append(
            {
                "suite": "end_to_end",
                "engine": name,
                "mode": result.diagnostics.get("mode", ""),
                "threads": result.diagnostics.get("threads", 1),
                "n": n,
                "dim": dim,
                "top_k": top_k,
                "time_ms": wall_ms,
                "native_compute_ms": result.diagnostics.get("compute_ms", ""),
                "speedup_vs_python": baseline_ms / wall_ms if wall_ms > 0 else None,
                "efficiency": None,
                "topk_match": ids == reference_ids,
            }
        )
    return rows


def print_synthetic(rows: list[dict]) -> None:
    print("\nC++ synthetic benchmark (compute-only, no IPC)")
    print(f"{'mode':<10}{'threads':>8}{'ms':>12}{'speedup':>10}{'efficiency':>12}")
    for row in rows:
        eff = "-" if row["efficiency"] is None else f"{row['efficiency']:.3f}"
        print(
            f"{row['mode']:<10}{row['threads']:>8}{row['compute_ms']:>12.4f}"
            f"{row['speedup_vs_seq']:>10.3f}{eff:>12}"
        )


def print_end_to_end(rows: list[dict]) -> None:
    print("\nEnd-to-end engine API (includes Python + IPC overhead for C++)")
    print(
        f"{'engine':<10}{'threads':>8}{'wall_ms':>12}{'native_ms':>12}{'speedup':>10}{'match':>8}"
    )
    for row in rows:
        native = row["native_compute_ms"]
        native_s = f"{native:.4f}" if isinstance(native, float) else "-"
        speed = row["speedup_vs_python"]
        speed_s = f"{speed:.3f}" if speed is not None else "-"
        print(
            f"{row['engine']:<10}{row['threads']:>8}{row['time_ms']:>12.4f}"
            f"{native_s:>12}{speed_s:>10}{str(row['topk_match']):>8}"
        )


def write_report(rows: list[dict], meta: dict, timestamp: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    columns = [
        "suite", "engine", "mode", "threads", "n", "dim", "top_k",
        "time_ms", "native_compute_ms", "speedup_vs_python", "speedup_vs_seq",
        "efficiency", "topk_match",
    ]
    latest = OUTPUT_DIR / "engine_benchmark.csv"
    stamped = OUTPUT_DIR / f"engine_benchmark_{timestamp}.csv"
    for path in (latest, stamped):
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            for row in rows:
                writer.writerow({column: row.get(column, "") for column in columns})
    (OUTPUT_DIR / "engine_benchmark_meta.json").write_text(
        json.dumps(meta, indent=2), encoding="utf-8"
    )
    return latest


def main() -> None:
    parser = argparse.ArgumentParser(description="Recommendation engine benchmarks")
    parser.add_argument("--synthetic-n", type=int, default=100_000)
    parser.add_argument("--synthetic-dim", type=int, default=128)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--n", type=int, default=5_000)
    parser.add_argument("--dim", type=int, default=128)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--e2e-repeats", type=int, default=3)
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()

    if args.quick:
        args.synthetic_n = 20_000
        args.synthetic_dim = 64
        args.repeats = 5
        args.n = 2_000
        args.dim = 64
        args.e2e_repeats = 2

    max_threads = min(os.cpu_count() or 4, 16)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    print(f"Hardware: {platform.processor() or platform.machine()}, "
          f"{os.cpu_count()} logical CPUs")
    print(f"Python {platform.python_version()}, NumPy {np.__version__}, "
          f"compiler: {find_compiler() or 'not found'}")

    synthetic_rows = run_synthetic_cpp(
        args.synthetic_n, args.synthetic_dim, args.repeats, max_threads
    )
    for row in synthetic_rows:
        row["suite"] = "synthetic_cpp"
        row["engine"] = "cpp"
        row["top_k"] = ""
        row["native_compute_ms"] = ""
        row["speedup_vs_python"] = ""
    print_synthetic(synthetic_rows)

    e2e_rows = run_end_to_end(
        args.n, args.dim, args.top_k, args.e2e_repeats, max_threads
    )
    print_end_to_end(e2e_rows)

    meta = {
        "timestamp": timestamp,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "compiler": find_compiler(),
        "max_threads": max_threads,
        "synthetic": {
            "n": args.synthetic_n,
            "dim": args.synthetic_dim,
            "repeats": args.repeats,
        },
        "end_to_end": {
            "n": args.n,
            "dim": args.dim,
            "top_k": args.top_k,
            "repeats": args.e2e_repeats,
        },
    }
    path = write_report(synthetic_rows + e2e_rows, meta, timestamp)
    print(f"\nCSV written: {path}")
    print(f"Meta written: {OUTPUT_DIR / 'engine_benchmark_meta.json'}")


if __name__ == "__main__":
    main()
