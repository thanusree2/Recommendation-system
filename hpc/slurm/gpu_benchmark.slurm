#!/usr/bin/env bash
#SBATCH --job-name=reco-gpu-bench
#SBATCH --output=logs/reco-gpu-bench-%j.out
#SBATCH --error=logs/reco-gpu-bench-%j.err
#SBATCH --time=00:30:00
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --gres=gpu:1

set -euo pipefail

# Edit these paths/modules for the target cluster. Param Rudra examples are
# intentionally generic because module names differ between installations.
PROJECT_DIR="${PROJECT_DIR:-$PWD}"
VENV_DIR="${VENV_DIR:-$PROJECT_DIR/.venv-gpu}"

# module load python/3.12
# module load cuda/12.x

cd "$PROJECT_DIR"
source "$VENV_DIR/bin/activate"

python -c "import torch; assert torch.cuda.is_available(), 'CUDA not visible'; print(torch.cuda.get_device_name(0))"
python -m hpc.benchmarks.gpu_benchmark --n 100000 --dim 128 --repeats 5
