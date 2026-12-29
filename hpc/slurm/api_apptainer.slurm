#!/bin/bash
# Generic SLURM launcher for the API on an HPC GPU node.
# Adapt partition, module names, container path, and DB URL to your site.
# The service is reachable only on the cluster network; use an SSH tunnel or
# the institution's approved reverse proxy. Do not expose compute nodes publicly.

#SBATCH --job-name=healthcare-api
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --output=healthcare-api-%j.out
#SBATCH --error=healthcare-api-%j.err
# Optional GPU request; remove if running the CPU-only configuration.
#SBATCH --gres=gpu:1

set -euo pipefail

PORT="${PORT:-8000}"
CONTAINER="${CONTAINER:-/path/to/healthcare.sif}"
DATABASE_URL="${DATABASE_URL:-sqlite:////scratch/${USER}/healthcare-api.db}"
UPLOAD_DIR="${UPLOAD_DIR:-/scratch/${USER}/healthcare-uploads}"
ENGINE_DEFAULT_BACKEND="${ENGINE_DEFAULT_BACKEND:-numpy}"
LLM_PROVIDER="${LLM_PROVIDER:-mock}"
LLM_BASE_URL="${LLM_BASE_URL:-}"
LLM_API_KEY="${LLM_API_KEY:-}"
LLM_MODEL="${LLM_MODEL:-llama3.1:8b}"

mkdir -p "${UPLOAD_DIR}"

if [[ "${ENGINE_DEFAULT_BACKEND}" == "cuda" ]]; then
  GPU_FLAG="--nv"
else
  GPU_FLAG=""
fi

export DATABASE_URL UPLOAD_DIR ENGINE_DEFAULT_BACKEND
export LLM_PROVIDER LLM_BASE_URL LLM_API_KEY LLM_MODEL
export ENVIRONMENT=production
export RUN_MIGRATIONS=true
export AUTO_CREATE_TABLES=false
export SEED_DEMO_ON_STARTUP=false

echo "Starting API on $(hostname):${PORT}"
echo "Backend: ${ENGINE_DEFAULT_BACKEND}"

srun apptainer exec ${GPU_FLAG} \
  --env DATABASE_URL="${DATABASE_URL}" \
  --env UPLOAD_DIR="${UPLOAD_DIR}" \
  --env ENGINE_DEFAULT_BACKEND="${ENGINE_DEFAULT_BACKEND}" \
  --env LLM_PROVIDER="${LLM_PROVIDER}" \
  --env LLM_BASE_URL="${LLM_BASE_URL}" \
  --env LLM_API_KEY="${LLM_API_KEY}" \
  --env LLM_MODEL="${LLM_MODEL}" \
  --env ENVIRONMENT="${ENVIRONMENT}" \
  --env RUN_MIGRATIONS="${RUN_MIGRATIONS}" \
  --env AUTO_CREATE_TABLES="${AUTO_CREATE_TABLES}" \
  --env SEED_DEMO_ON_STARTUP="${SEED_DEMO_ON_STARTUP}" \
  --env SECRET_KEY="${SECRET_KEY:?set SECRET_KEY before submitting}" \
  "${CONTAINER}" \
  uvicorn app.main:app --host 0.0.0.0 --port "${PORT}" --workers 1
