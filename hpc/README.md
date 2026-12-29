# HPC / GPU Benchmarking

This folder contains the GPU-readiness and CPU-vs-GPU benchmarking layer for the
recommendation engine. It is intentionally separate from the production
backends so no benchmark dependency is required to run the website.

## Important: current machine has no GPU

The current development machine has an Intel CPU and **no CUDA GPU / toolkit**.
Therefore:

- No real GPU timing has been measured here.
- The optional PyTorch CUDA backend raises `EngineUnavailableError` instead of
  pretending to run on a GPU when PyTorch/CUDA is unavailable.
- GPU rows in the benchmark are written as `unavailable` until the harness runs
  on a CUDA machine.

See [`RESULTS.md`](RESULTS.md) for the measured CPU results and the accuracy /
speed interpretation.

## Quick start (CPU)

From the project root:

```powershell
# Fast verification of the harness
.\.venv\Scripts\python.exe -m hpc.benchmarks.gpu_benchmark --quick

# Larger benchmark; CUDA rows appear automatically on a GPU machine
.\.venv\Scripts\python.exe -m hpc.benchmarks.gpu_benchmark
```

Outputs:

- `data/processed/gpu_benchmark.csv`
- `data/processed/gpu_benchmark_<timestamp>.csv`
- `data/processed/gpu_benchmark_meta.json`

## GPU node

Follow [`gpu/README.md`](gpu/README.md), then run the same command. A generic
SLURM example is in [`slurm/gpu_benchmark.slurm`](slurm/gpu_benchmark.slurm).
Param Rudra notes are in [`param_rudra/README.md`](param_rudra/README.md).

## What the benchmark compares

For identical normalized data and the same cosine top-k request:

| Row | Meaning |
|---|---|
| `cpu / float64` | Accuracy reference and CPU baseline |
| `cpu / float32` | Precision-loss proxy, **not** a GPU measurement |
| `cuda / float32` | Real GPU measurement when CUDA is available |
| `cuda / float64` | Higher-precision GPU measurement when available |

The harness reports:

- host-to-device, score, top-k, and device-to-host time separately;
- end-to-end latency;
- speedup versus CPU float64;
- top-k match and overlap;
- maximum and mean absolute score difference.

## Why accuracy can differ

The ranking formula is the same on CPU and GPU: normalize vectors, compute dot
products, then take the largest scores. Floating-point precision can change the
last few digits:

- `float32` normally changes scores by roughly `1e-7..1e-5` on this workload.
- Top-k usually stays identical.
- Near-tied candidates can swap order because their scores differ by less than
  floating-point noise.
- `float64` reduces this error but is slower, especially on consumer GPUs.

Accuracy is therefore checked empirically with `topk_match`, `topk_overlap`,
and score differences. The benchmark does **not** claim that a GPU is always
more accurate; it measures the actual device.

## Why speed can be lower on a GPU

For small datasets, transfer and kernel-launch overhead can make a GPU slower
than NumPy. GPU acceleration becomes useful for large candidate counts, large
embedding dimensions, or batched queries. The included timing separates
transfer from compute so this trade-off is visible.

## Files

```text
hpc/
  README.md
  RESULTS.md
  benchmarks/
    gpu_benchmark.py
  gpu/
    README.md
  slurm/
    gpu_benchmark.slurm
    api_apptainer.slurm
  param_rudra/
    README.md
```
