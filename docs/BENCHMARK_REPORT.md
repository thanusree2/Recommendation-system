# Benchmark Report — CPU Recommendation Engine

These are **measured** results from the benchmark harness
(`recommendation_engine/benchmarks/runner.py`), not estimates.

## Environment

| Item | Value |
|---|---|
| OS | Windows (NT 10.0.26200), x64 |
| CPU | 12th Gen Intel Core i5-1235U — 10 cores / 12 logical threads |
| RAM | 7.7 GB |
| Compiler | MinGW-w64 GCC 16.2.0 (`tools/w64devkit`) |
| Flags | `-O3 -std=c++17 -march=native -fopenmp` |
| Python / NumPy | 3.12.0 / 2.5.5 |
| Vectorization | report shows **32-byte (AVX2) vectors, unroll factor 4**; 17 vectorized lines |

## Experiment 1 — synthetic C++ (compute-only, no IPC)

The C++ `benchmark` binary generates data in-process and times only the scoring
kernel, so OpenMP/SIMD scaling is isolated from Python and process overhead.
Dataset: **n = 100,000 candidates, dim = 128, cosine**, 10 repeats.

| mode | threads | ms | speedup vs seq | efficiency |
|---|---:|---:|---:|---:|
| seq | 1 | 11.3774 | 1.000 | – |
| omp | 1 | 11.9176 | 0.955 | 0.955 |
| omp | 2 | 9.0401 | 1.259 | 0.629 |
| omp | 4 | 5.4033 | 2.106 | 0.526 |
| omp | 8 | **3.6291** | **3.135** | 0.392 |
| omp | 12 | 3.7278 | 3.052 | 0.254 |
| simd | 1 | 10.2291 | 1.112 | – |
| omp_simd | 1 | 8.6185 | 1.320 | 1.320 |
| omp_simd | 2 | 6.2557 | 1.819 | 0.909 |
| omp_simd | 4 | 5.2739 | 2.157 | 0.539 |
| omp_simd | 8 | 4.0374 | 2.818 | 0.352 |
| omp_simd | 12 | **2.9840** | **3.813** | 0.318 |

`Speedup = sequential_time / parallel_time`,
`Efficiency = speedup / threads`.

### Analysis
- OpenMP peaks at **3.14× on 8 threads**; 12 threads is slightly slower because
  the CPU has 10 physical cores (hyper-threading) and thread overhead grows.
- Efficiency falls as threads increase — normal for a small, memory-bound
  workload. Larger `n·dim` would improve it.
- Explicit SIMD alone is only ~1.11× because `-O3 -march=native` already
  auto-vectorizes the plain loop (the report confirms both `dot_scalar` and
  `dot_simd` vectorized). Cosine also needs a second pass for the magnitude,
  making it memory-bound.
- Combined OpenMP + SIMD reaches **3.81×**.

## Experiment 2 — end-to-end engine API (includes IPC)

Same public `recommend()` call on 5,000 candidates × dim 128, median of 3 runs.
For C++, the wall time includes Python serialization + process startup; the
`native_ms` column is the engine's internal compute time.

| engine | threads | wall ms | native compute ms | speedup vs python | Top-K match |
|---|---:|---:|---:|---:|---|
| python | 1 | 99.2909 | – | 1.000 | True |
| numpy | 1 | 91.3073 | – | 1.087 | True |
| cpp | 1 | 102.5207 | 0.6632 | 0.968 | True |
| cpp_omp | 12 | 98.4795 | 1.4943 | 1.008 | True |

### Analysis
- Native C++ compute is **0.66 ms**, but wall time is **~102 ms** — the
  subprocess/IPC boundary dominates for this size. This is why end-to-end
  speedup is ~1× even though the kernel is fast.
- **All backends produced identical Top-K ids** (correctness holds).
- This motivates a later optimization: a persistent native server or a
  `pybind11` extension to remove per-call process startup.

## Reproduce

```powershell
.\.venv\Scripts\python.exe -m recommendation_engine.cpp.build --force --vec-report
.\.venv\Scripts\python.exe -m recommendation_engine.benchmarks.runner
# smaller/faster:
.\.venv\Scripts\python.exe -m recommendation_engine.benchmarks.runner --quick
```

Outputs:
- `data/processed/engine_benchmark.csv`
- `data/processed/engine_benchmark_<timestamp>.csv`
- `data/processed/engine_benchmark_meta.json`
- `recommendation_engine/cpp/build/vec_report.txt`

## GPU / HPC comparison

A separate harness at `hpc/benchmarks/gpu_benchmark.py` compares CPU float64,
CPU float32 (precision proxy), and optional CUDA float32/float64. It reports
H2D, score, top-k, D2H, total time, speedup, top-k match/overlap, and score
differences.

This machine has **no CUDA GPU**, so no GPU timing is claimed. Measured CPU-only
results (n=100,000, dim=128, top-k=10) are in `hpc/RESULTS.md`. On a CUDA node:

```powershell
python -m hpc.benchmarks.gpu_benchmark
```

See `hpc/README.md`, `hpc/gpu/README.md`, and
`hpc/slurm/gpu_benchmark.slurm`.

## Honest limitations
- Single machine, single run set; turbo/thermal and background load add noise.
- 10 physical cores but 12 logical → efficiency is bounded.
- Workload is uniform random data; real embeddings have different locality.
- Similarity scores are relevance signals, **not** medical risk scores.
