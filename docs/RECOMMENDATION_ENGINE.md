# Recommendation Engine (standalone package)

`recommendation_engine/` is a **reusable, domain-independent** parallel
recommendation engine. It has no dependency on FastAPI, the healthcare website,
PostgreSQL, BeautifulSoup, or any specific dataset. It consumes numeric
embeddings and returns ranked items.

```
recommendation_engine/
├── core/            types, validation, similarity math, exceptions
├── interfaces/      BaseRecommendationEngine + registry
├── backends/        python (reference), numpy (vectorized), cpp (native)
├── ranking/         deterministic Top-K
├── cpp/             recommend.cpp + build.py
├── tests/           correctness + cross-backend contract tests
└── demo.py          runnable example
```

## Public contract

```python
from recommendation_engine import Candidate, EngineConfig, get_engine

engine = get_engine("numpy")          # "python" | "numpy" | "cpp"
result = engine.recommend(
    query_embedding=[0.2, 0.4, 0.7],
    candidates=[
        Candidate("item_001", [0.3, 0.5, 0.6], {"type": "example"}),
        Candidate("item_002", [0.1, 0.9, 0.2]),
    ],
    top_k=5,
    config=EngineConfig(metric="cosine", batch_size=1024),
    query_id="user_001",              # self-recommendation protection
)
for rec in result.recommendations:
    print(rec.item_id, rec.score, rec.metadata)
```

`EngineResult` is identical for every backend:
`query_id`, `backend`, `recommendations[]`, `dimension`, `num_candidates`,
`elapsed_ms`.

## Algorithms

- **Dot product**: `sum(q[i] * c[i])`.
- **Cosine**: `dot(q, c) / (|q| * |c|)`; a zero vector yields score `0.0`
  (defined, deterministic).
- **NumPy vectorization**: normalize rows of matrix `X` (n×d), then one
  matrix-vector product `S = X @ q` per batch gives all similarities at once.
- **Batching / memory**: we never build the full `n×n` similarity matrix.
  Only a `batch_size × d` block and a running top-K pool are kept, so score
  memory is `O(batch_size)`.
- **Top-K**: higher score first; equal scores break by `item_id` ascending
  (reproducible ties). The C++ backend uses `std::partial_sort` (O(n log k)).

## Edge cases handled

Empty candidate list, zero vectors, NaN/infinite values, non-numeric input,
dimension mismatch, duplicate ids, `top_k` > n, `top_k = 0`, negative `top_k`,
minimum-score filtering, self-exclusion (`query_id` / `exclude_ids`), and ties.

## C++ backend protocol

The native executable speaks a compact binary protocol over stdin/stdout (no
JSON dependency). Header: `dim, n, top_k, metric, has_min, min_score`, then the
query vector, then each candidate as `id_len, id bytes, embedding`. Output is
`count` followed by `score, id_len, id` records. On Windows the program forces
stdin/stdout to **binary mode** because text mode corrupts binary bytes.

## Build / run / test

```powershell
# compile the C++ backend (uses tools/w64devkit or CXX/PATH g++)
.\.venv\Scripts\python.exe -m recommendation_engine.cpp.build --force

# demo across all backends
.\.venv\Scripts\python.exe -m recommendation_engine.demo

# engine tests only
.\.venv\Scripts\python.exe -m pytest recommendation_engine/tests -v

# full project tests
.\.venv\Scripts\python.exe -m pytest
```

## Performance note

`elapsed_ms` for the C++ backend includes Python↔process startup overhead
(tens of ms), which dominates on tiny inputs. Fair compute-only benchmarks with
repeated runs come in the benchmarking phase; OpenMP/SIMD arrive in Phase 3.

## HPC backends (OpenMP + SIMD)

The native binary implements four modes, each exposed as a backend:

| backend | mode | description |
|---|---|---|
| `cpp` | 0 | sequential |
| `cpp_omp` | 1 | OpenMP `parallel for` over candidates |
| `cpp_simd` | 2 | `#pragma omp simd` inner dot/magnitude loops |
| `cpp_omp_simd` | 3 | OpenMP + SIMD combined |

Construct with `threads=` / `repeat=` to control threads and internal timing:

```python
from recommendation_engine.backends.cpp_backend import CppOpenMPEngine
engine = CppOpenMPEngine(threads=8, repeat=10)
result = engine.recommend(query, candidates, top_k=10)
print(result.diagnostics)  # {'compute_ms': ..., 'threads': 8, 'mode': 1}
```

`EngineResult.diagnostics["compute_ms"]` is the native scoring time
(excludes Python/IPC), which is what the benchmark harness uses.

**Memory layout:** embeddings are stored in one contiguous row-major buffer
(`embeddings + i*dim`), improving cache locality versus `vector<vector<double>>`.

**Vectorization evidence:** build with `--vec-report`; the report shows
32-byte (AVX2) vectorized loops with unroll factor 4. We verify rather than
assume vectorization.

**Benchmarks:** see `docs/BENCHMARK_REPORT.md` and
`python -m recommendation_engine.benchmarks.runner`.

## Embeddings and domain adapters

The engine stays numerical and domain-free. Two small optional layers connect it
to real data:

- `recommendation_engine/embeddings/`:
  - `HashingTextEmbedder` - deterministic, dependency-free feature hashing
    (words + bigrams, L2-normalized). Runs offline; no model download.
  - `SentenceTransformerEmbedder` - optional, imported lazily and only usable if
    `sentence-transformers` is installed.
- `recommendation_engine/adapters/`:
  - `HealthcareAdapter` maps resource rows (id, embedding, type, title,
    specialty, provenance...) to engine `Candidate`s.
  - `EcommerceAdapter` proves the same engine serves a second domain with no
    core changes.
  - `DomainAdapter` documents the protocol a new domain implements.

The FastAPI layer selects the embedder and adapter; the engine itself never
imports them.

## Optional CUDA backend (honest by design)

`cuda` is registered as an optional PyTorch backend. When PyTorch sees a CUDA
device it runs float32 scoring/top-k on the GPU and reports H2D/compute/D2H
timings plus the GPU name in `diagnostics`. When PyTorch or CUDA is absent it
raises `EngineUnavailableError`; the API falls back to NumPy and reports
`backend="numpy"`, `requested_backend="cuda"`, `fallback_used=true`. No code path
claims GPU execution without real CUDA execution.

A separate benchmark harness (`hpc/benchmarks/gpu_benchmark.py`) compares CPU
float64, CPU float32, and optional CUDA float32/float64 when PyTorch sees a GPU.
It reports transfer time, compute time, top-k time, latency, and accuracy
differences. No GPU numbers are claimed on this machine; see `hpc/README.md`
and `hpc/RESULTS.md`. The web API exposes `POST /engine/compare` and
`GET /engine/performance` for CPU-vs-GPU comparison clients. The Aarogya Marg
website at `/ui/` uses these values for its live care board and shows CUDA as
unavailable when no measured GPU row exists.

## Current limitations

- C++ scoring is parallel/SIMD; C++ Top-K selection is still sequential
  (ranking is cheap relative to scoring).
- CUDA requires a separate CUDA-enabled PyTorch wheel and an NVIDIA GPU; it is
  optional and not installed in the base environment.
- Batching implemented in NumPy; C++ batching/streaming is a later optimization.
- Similarity is a relevance signal, never a medical diagnosis.
