# GPU Benchmark Harness

`gpu_benchmark.py` compares CPU and CUDA cosine top-k. It uses NumPy for the
CPU reference and PyTorch only when a CUDA device is available.

## Inputs

| Argument | Default | Meaning |
|---|---:|---|
| `--n` | 100000 | number of candidates |
| `--dim` | 128 | embedding dimension |
| `--top-k` | 10 | recommendations returned |
| `--repeats` | 5 | measured repetitions after warm-up |
| `--seed` | 42 | deterministic data |
| `--quick` | off | 20k candidates, 64 dimensions, 3 repeats |
| `--no-gpu` | off | skip CUDA detection |

## Outputs

`data/processed/gpu_benchmark.csv` contains one row per tested device/dtype.
CUDA rows include:

- `h2d_ms`: host-to-device transfer
- `score_ms`: matrix-vector score kernel
- `topk_ms`: top-k selection
- `d2h_ms`: device-to-host transfer
- `total_ms`: sum of the four phases
- `speedup_vs_cpu_f64`
- `topk_match`, `topk_overlap`, and score differences

If CUDA is unavailable, the script writes one `cuda / unavailable` row and a
reason in `notes`. It never invents GPU timings.

## Method

1. Generate a deterministic Gaussian matrix and query.
2. Normalize every row and the query.
3. CPU reference: float64 `matrix @ query`, then stable top-k.
4. CPU float32: same calculation at lower precision (precision proxy only).
5. CUDA: transfer normalized tensors, run `x @ q`, run `torch.topk`, transfer
   results back. Warm up once, then report medians.

## Accuracy checks

`topk_match` is strict list equality. `topk_overlap` counts shared ids and
tolerates reordering of near-ties. Score differences are computed against the
CPU float64 scores.

## Run

```powershell
.\.venv\Scripts\python.exe -m hpc.benchmarks.gpu_benchmark --quick
.\.venv\Scripts\python.exe -m hpc.benchmarks.gpu_benchmark
```
