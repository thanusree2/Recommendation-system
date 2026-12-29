# GPU Node Setup

These steps are for a Linux HPC GPU node. Do not install CUDA or GPU wheels on
the CPU development machine; the harness falls back to CPU safely.

## 1. Confirm the GPU

```bash
nvidia-smi
```

Confirm the driver is working and note the GPU model and memory.

## 2. Create an isolated environment

```bash
cd /path/to/C-DAC_Project
python3 -m venv .venv-gpu
source .venv-gpu/bin/activate
python -m pip install --upgrade pip
python -m pip install numpy
```

## 3. Install a CUDA-enabled PyTorch build

Use the wheel index that matches the node's CUDA driver. Check the current
PyTorch installation selector rather than guessing a CUDA version:

<https://pytorch.org/get-started/locally/>

Example shape (replace `cuXXX` with the supported CUDA wheel):

```bash
python -m pip install torch --index-url https://download.pytorch.org/whl/cuXXX
```

## 4. Verify CUDA inside Python

```bash
python -c "import torch; print(torch.__version__); print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0))"
```

`torch.cuda.is_available()` must print `True`.

## 5. Run the benchmark

```bash
python -m hpc.benchmarks.gpu_benchmark --n 100000 --dim 128 --repeats 5
```

Real `cuda / float32` and `cuda / float64` rows should now appear in
`data/processed/gpu_benchmark.csv`.

## 6. Optional: test the engine backend

The `cuda` backend is a real optional PyTorch implementation: it runs scoring
and top-k on the GPU when `torch.cuda.is_available()` is true, and raises
`EngineUnavailableError` otherwise. On a CUDA node, test it with
`get_engine("cuda")` or `POST /api/v1/engine/compare`; on a CPU-only host the
same call reports that CUDA is unavailable. The benchmark harness remains the
supported way to compare hardware precisely.

## Notes

- Use `--quick` for a smoke test.
- Keep `--repeats` at 5 or more for stable medians.
- Run on an exclusive GPU allocation so another job does not distort timings.
- If PyTorch cannot see CUDA, check the driver/CUDA wheel match and that the
  job actually received a GPU (`nvidia-smi`).
