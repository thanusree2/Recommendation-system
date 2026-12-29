# Deployment guide

The API is a standard FastAPI/uvicorn service. The quickest public deployment
is one Linux VM running Docker Compose with PostgreSQL and optional Caddy TLS.
HPC deployments usually run the same image behind an SSH tunnel or an
institutional reverse proxy; compute nodes must not be exposed directly.

## What works today

- FastAPI API + Swagger, JWT auth, PostgreSQL or SQLite, uploads, RAG chat,
  synthetic demo directory, and the CPU/CUDA recommendation engine.
- The static **Aarogya Marg** website is served at `/ui/` from `frontend/`
  (included in the Docker image and Apptainer definition).
- `GET /api/v1/engine/performance` reads `data/processed/gpu_benchmark.csv`.
- `POST /api/v1/engine/compare` runs the same ranking on CPU and CUDA and
  returns both timings plus top-k agreement. On a CPU-only host it returns
  `gpu_available: false` and a reason; it never fabricates GPU numbers.
- `GET /api/v1/health` for liveness/health checks.

## Local Docker/VM test

Use this before touching a public server. Docker Desktop/Engine must be
running first (`docker info` should succeed).

1. Create a local env file from the template and replace the secret/password
   placeholders:

   ```powershell
   Copy-Item deploy\.env.production.example .env
   ```

2. Start PostgreSQL + API (no TLS proxy locally):

   ```powershell
   docker compose up -d --build
   docker compose ps
   ```

3. Check the API and website:

   ```powershell
   Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
   Start-Process http://127.0.0.1:8000/ui/
   Start-Process http://127.0.0.1:8000/docs
   ```

4. In Swagger, call `POST /api/v1/auth/register`, log in at
   `POST /api/v1/auth/login`, authorize with the token, then call
   `POST /api/v1/recommendations/compare` with a query such as
   `high blood pressure and heart healthy diet`. The CPU result should show a
   measured time; the GPU result is `null` with a message on a machine without
   CUDA.

5. Stop the stack when finished:

   ```powershell
   docker compose down
   ```

If Docker Desktop cannot start, run the same steps on a small Ubuntu VM instead.

## Cloud VM (public website)

1. Create an Ubuntu 22.04/24.04 VM with at least 2 vCPU, 4 GB RAM, and a
   public IPv4. Open only SSH, HTTP, and HTTPS in the firewall.
2. Install Docker Engine and the Compose plugin.
3. Copy the repository to the VM (or pull it from your Git host).
4. Create the production environment file:

   ```bash
   cp deploy/.env.production.example .env
   # edit .env: set SECRET_KEY, POSTGRES_PASSWORD, CORS_ORIGINS, DOMAIN,
   # and LLM_* if using a real provider
   ```

5. Point a DNS `A`/`AAAA` record for `DOMAIN` at the VM.
6. Start the stack with TLS:

   ```bash
   docker compose --profile proxy up -d --build
   docker compose ps
   docker compose logs -f api
   ```

   Without a domain/TLS, run only the API (it binds to localhost by default):

   ```bash
   docker compose up -d --build
   ```

   For deliberate direct public exposure, set `API_BIND=0.0.0.0` and open port
   8000 in the firewall instead of using the TLS proxy.

7. Verify:

   ```bash
   curl http://127.0.0.1:8000/api/v1/health
   curl -I https://YOUR_DOMAIN/ui/
   curl https://YOUR_DOMAIN/api/v1/health
   ```

8. Create the first user/admin through `/api/v1/auth/register`, then promote it
   with the documented SQL/database command for admin-only endpoints.
9. Optional demo data only: set `SEED_DEMO_ON_STARTUP=true` once, restart, then
   set it back to `false`.

Migrations run automatically from `deploy/entrypoint.sh` (`alembic upgrade
head`). `AUTO_CREATE_TABLES=false` in production.

### Production notes

- Use PostgreSQL with a strong password; SQLite is for local/demo only. If the
  password contains URL-reserved characters (`@`, `:`, `/`, `%`), URL-encode it
  or set `DATABASE_URL` explicitly instead of relying on the Compose default.
- Put TLS in front of the API. Caddy is optional (`--profile proxy`); Nginx or
  a cloud load balancer works too.
- Set `CORS_ORIGINS` to the exact allowed browser origin(s), not `*`.
- Back up PostgreSQL and `data/uploads`; uploads may contain sensitive reports.
- Do not log request bodies, tokens, report text, or LLM prompts.
- A real LLM provider receives the question and retrieved resource snippets.
  Tell users, obtain consent, and never send identifiable reports/records.
- Scale horizontally only with shared PostgreSQL and object storage. Local
  uploads on one container are not shared across replicas.

## HPC deployment (Param Rudra / NVIDIA / SLURM)

HPC login/compute nodes are normally not public web hosts. Run the API on a
compute node with a GPU allocation and reach it through an SSH tunnel or the
institution's approved reverse proxy.

1. Build the Apptainer image from the project root on a cluster build node with
   `apptainer` and fakeroot support (internet access is needed for the first
   build because it downloads Python packages). The definition includes a
   CUDA-enabled PyTorch wheel for the GPU backend:

   ```bash
   apptainer build --fakeroot deploy/healthcare.sif deploy/healthcare.def
   ```

   If your cluster does not allow `--fakeroot` on the login node, use a build
   node/CI runner or ask the cluster admins for the approved image-build route.
   Change the `cu121` wheel index in `deploy/healthcare.def` if the GPU driver
   needs a different CUDA wheel (`cu118`, `cu124`, etc.).

2. Check the image sees the GPU inside the allocation:

   ```bash
   apptainer exec --nv deploy/healthcare.sif \
     python -c "import torch; print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'no cuda')"
   ```

3. Submit the API job. Set a real `SECRET_KEY`; use the absolute image path.
   The SLURM script automatically requests one GPU (`--gres=gpu:1`), binds the
   API on the node, and runs migrations. For a short demo it defaults to SQLite
   on `/scratch` and uploads on `/scratch`; use PostgreSQL for anything shared
   or persistent.

   ```bash
   export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
   export CONTAINER="$PWD/deploy/healthcare.sif"
   export ENGINE_DEFAULT_BACKEND=cuda
   sbatch --export=ALL hpc/slurm/api_apptainer.slurm
   squeue -u "$USER"
   tail -f healthcare-api-<jobid>.out
   ```

4. Find the assigned node and open a local tunnel from your laptop:

   ```bash
   ssh -N -L 8000:NODE_HOSTNAME:8000 USER@CLUSTER_LOGIN
   ```

   Then verify locally with `Invoke-RestMethod http://127.0.0.1:8000/api/v1/health`
   and open `http://127.0.0.1:8000/docs` for Swagger. Call
   `POST /api/v1/recommendations/compare`; with a working CUDA node the GPU
   result shows measured latency and `topk_match`. If CUDA is not visible, the
   API still returns the CPU ranking and says why GPU is unavailable.

5. Real LLM on the cluster: if the cluster permits Ollama on the GPU allocation
   (or provides an approved inference endpoint), set `LLM_PROVIDER`,
   `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL` through the job environment.
   Keep the model and API on the same node/allocation so prompts do not leave
   the cluster. Otherwise leave `LLM_PROVIDER=mock` for the demo.

For the GPU benchmark itself (independent of the web API), see
`hpc/README.md` and `hpc/gpu/README.md`. `hpc/slurm/api_apptainer.slurm` is a
generic starting point; adapt module names, partitions, memory, and database
URL to Param Rudra's current configuration.

## Docker / Apptainer files

- `Dockerfile` - Python 3.12 image with Tesseract, migrations, non-root user.
- `docker-compose.yml` - PostgreSQL + API, optional Caddy TLS profile.
- `deploy/Caddyfile` - HTTPS reverse proxy and security headers.
- `deploy/entrypoint.sh` - runs Alembic before uvicorn.
- `deploy/healthcare.def` - Apptainer image with CUDA-enabled PyTorch.
- `hpc/slurm/api_apptainer.slurm` - generic GPU-node API job.
- `deploy/.env.production.example` - production environment template.

## GitHub push (after tests pass)

From the project root, after the local/VM/GPU checks you care about:

```powershell
git init
git add .
git status
# Confirm .env, backend/.env, *.db, data/uploads, *.sif, and build outputs
# are NOT staged. If any secret appears, unstage it and add it to .gitignore.
git commit -m "feat: healthcare recommendation platform with CPU/GPU window"
git branch -M main
git remote add origin https://github.com/<your-user>/<your-repo>.git
git push -u origin main
```

Never commit `.env` files, API keys, database files, or generated `.sif` images.
If Git asks for credentials, use a personal access token/credential manager;
do not paste tokens into chat or source files.

## Not included yet

The frontend is a static vanilla HTML/CSS/JS demo, not a production React build.
Browser end-to-end automation and load testing are still future work. A real
production launch also still needs a licensed content/provider source,
monitoring, backups, and a privacy/security review.

