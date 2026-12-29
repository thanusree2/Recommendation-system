# CPU vs GPU Benchmark Results

These are measured results from
`hpc/benchmarks/gpu_benchmark.py`. No GPU numbers are included because this
machine has no CUDA device or PyTorch installation.

## Environment

| Item | Value |
|---|---|
| OS | Windows, x64 |
| CPU | Intel Core i5-1235U (10 cores / 12 logical threads) |
| NumPy | 2.5.5 |
| PyTorch | not installed |
| CUDA | unavailable |
| Dataset | n = 100,000, dim = 128, top-k = 10, 5 repeats |
| Metric | cosine |

## Measured results

| Device | Dtype | Total ms | Speedup vs CPU f64 | Top-K match | Overlap | Max abs score diff |
|---|---|---:|---:|---|---:|---:|
| CPU | float64 | 18.217 | 1.000 | true | 10/10 | 0 |
| CPU | float32 | 16.406 | 1.110 | true | 10/10 | 5.075e-08 |
| CUDA | - | not measured | - | - | - | - |

The CPU float32 row is a **precision proxy**, not a GPU result. It shows that
lower precision changed scores by about `5e-8` and did not change the top-10
on this run.

## GPU accuracy and speed: what we can and cannot say

### Accuracy

- Exact mathematical result: same cosine formula and same requested top-k.
- GPU float32 can differ from CPU float64 by a small amount, typically around
  `1e-7..1e-5` depending on data and reduction order.
- Top-k is expected to match unless two candidates are almost tied.
- The harness must be run on the target GPU to report a real accuracy delta.
  No GPU delta is claimed here.

### Speed

- No real GPU speedup is claimed.
- CPU float32 was only about `1.11x` faster than float64 on this workload; the
  operation is memory-bound and uses BLAS on the CPU.
- GPU speed depends on transfer overhead, kernel launch, GPU model, and batch
  size. Small workloads can be slower on GPU; large `n × dim` workloads are the
  intended acceleration case.
- The CUDA timing separates H2D, score, top-k, and D2H so the transfer cost is
  visible instead of being hidden in one total.

## Reproduce

```powershell
.\.venv\Scripts\python.exe -m hpc.benchmarks.gpu_benchmark
```

On a CUDA node, `pip install torch` with the CUDA wheel for that node, then run
the same command. The script appends real `cuda / float32` and
`cuda / float64` rows automatically.

## Honest limitations

- One CPU, one run set; thermal and background load add noise.
- Synthetic Gaussian vectors are not identical to real sentence embeddings.
- No GPU benchmark exists yet because no CUDA hardware is available here.
- Similarity is a relevance signal, not a medical risk score.
