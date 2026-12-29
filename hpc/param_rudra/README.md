# Param Rudra Notes

Param Rudra is the target HPC system for GPU experiments. Cluster module names
and partitions change, so verify them with the site documentation before
submitting.

Typical flow:

```bash
# 1. Allocate a GPU interactively
srun --gres=gpu:1 --cpus-per-task=8 --mem=16G --time=00:30:00 --pty bash

# 2. Load the site Python/CUDA modules
module avail
module load python
module load cuda

# 3. Activate a Linux virtual environment
cd /path/to/C-DAC_Project
python3 -m venv .venv-gpu
source .venv-gpu/bin/activate
python -m pip install --upgrade pip
python -m pip install numpy
python -m pip install torch --index-url https://download.pytorch.org/whl/cuXXX

# 4. Confirm and benchmark
nvidia-smi
python -m hpc.benchmarks.gpu_benchmark --n 100000 --dim 128 --repeats 5
```

For batch jobs:

```bash
sbatch hpc/slurm/gpu_benchmark.slurm
```

Set `PROJECT_DIR` and `VENV_DIR` if the defaults do not match the cluster
filesystem. Do not run GPU benchmarks on a login node.

## What to record

Keep `data/processed/gpu_benchmark_<timestamp>.csv` and
`data/processed/gpu_benchmark_meta.json` with the GPU model, CUDA version, and
PyTorch version. Update `hpc/RESULTS.md` with measured values only.
