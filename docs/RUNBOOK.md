# Runbook

Everything below is for Windows PowerShell unless noted. Run commands from the
project root:

```powershell
cd C:\Users\murar\Desktop\C-DAC_Project
```

## What runs where

- **Backend:** FastAPI at `http://127.0.0.1:8000`
- **Website:** Aarogya Marg at `http://127.0.0.1:8000/ui/`
- **API docs:** Swagger at `/docs`
- **Recommendation engine:** standalone Python package in `recommendation_engine/`
- **Database:** SQLite by default; PostgreSQL optional
- **LLM:** offline mock by default; Ollama or another OpenAI-compatible provider optional

## 1. Prerequisites

Required:

- Python 3.12
- Git (for GitHub later)

Optional:

- Docker Desktop (full PostgreSQL + API stack)
- A C++ compiler (native engine backends); the bundled compiler is under
  `tools/w64devkit` on this machine
- Ollama (free local LLM)
- CUDA GPU + CUDA PyTorch (real GPU timings)

## 2. First-time Python setup

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If activation is blocked:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Or skip activation and always call Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 3. Create backend settings

```powershell
Copy-Item backend\.env.example backend\.env
```

The defaults work for local development:

```text
DATABASE_URL=sqlite:///./data/dev.db
AUTO_CREATE_TABLES=true
SEED_DEMO_ON_STARTUP=true
ENGINE_DEFAULT_BACKEND=numpy
LLM_PROVIDER=mock
```

Start the backend from the project root so `./data/dev.db` resolves to the
project `data/` folder.

If you want a clean demo database, stop the API and delete `data/dev.db`; it is
recreated and seeded on the next start.

## 4. Build the native C++ engine (optional)

NumPy works without this. To build the native backends:

```powershell
.\.venv\Scripts\python.exe -m recommendation_engine.cpp.build --force
```

Check the output:

```powershell
Get-ChildItem recommendation_engine\cpp\build
```

If no compiler is found, install MinGW/MSYS2 or use `ENGINE_DEFAULT_BACKEND=numpy`.
The app falls back to NumPy honestly.

## 5. Run the recommendation engine directly

```powershell
.\.venv\Scripts\python.exe -m recommendation_engine.demo
```

Expected: the same query/candidates ranked by `python`, `numpy`, and `cpp`.
`cpp` is skipped with an "unavailable" message if the native binary is missing.

Optional engine tests:

```powershell
.\.venv\Scripts\python.exe -m pytest recommendation_engine/tests -o addopts=""
```

Optional CPU benchmark:

```powershell
.\.venv\Scripts\python.exe -m recommendation_engine.benchmarks.runner --quick
```

Optional CPU/GPU benchmark (CUDA row says unavailable on this laptop).
`--quick` writes separate `gpu_benchmark_quick*` files, leaving the canonical
full-size artifact served by the API unchanged:

```powershell
.\.venv\Scripts\python.exe -m hpc.benchmarks.gpu_benchmark --quick
.\.venv\Scripts\python.exe -m hpc.benchmarks.gpu_benchmark
```

## 6. Run all tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Expected: **262 passed**.

## 7. Start the backend

```powershell
.\run-api.ps1
```

No auto-reload:

```powershell
.\run-api.ps1 -Port 8000 -NoReload
```

Different port:

```powershell
.\run-api.ps1 -Port 8010
```

Open:

- Website: `http://127.0.0.1:8000/ui/`
- Swagger: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/api/v1/health`

The website is static HTML/CSS/JS in `frontend/`, served by FastAPI at `/ui/`.
It uses the same origin as the API, so no separate Node server or CORS setup is
needed for local use.

### Website smoke check

1. Open `http://127.0.0.1:8000/ui/`. The header should show **API online** and
   the care board should fill with the directory and benchmark values.
2. Click **Sign in**, switch to **Create account**, and register a demo user
   (password at least 8 characters).
3. Use a quick search such as **Blood pressure**. Matches are grouped into
   places, doctors, videos, and reading. CUDA is shown as unavailable on a
   CPU-only host.
4. Add a hospital or doctor to the visit list, open **Visit list** in the header,
   and try **Mark done** or **Remove**.
5. Ask the care assistant a suggested prompt. The default mock provider works
   offline and returns source chips. The visit list and chat are saved to the
   signed-in account.

The site is a demo navigator: it does not diagnose, book real appointments, or
contact providers. Directory entries and booking URLs are synthetic.

Stop it with `Ctrl+C`.

## 8. Test the API manually (optional)

Register and log in:

```powershell
$base = "http://127.0.0.1:8000/api/v1"
$email = "demo@example.com"
$password = "StrongPass123"

Invoke-RestMethod -Method Post -Uri "$base/auth/register" `
  -ContentType "application/json" `
  -Body (@{email=$email; password=$password; full_name="Demo User"} | ConvertTo-Json)

$login = Invoke-RestMethod -Method Post -Uri "$base/auth/login" `
  -ContentType "application/json" `
  -Body (@{email=$email; password=$password} | ConvertTo-Json)

$headers = @{ Authorization = "Bearer $($login.access_token)" }
```

Run the CPU/GPU recommendation comparison:

```powershell
$compare = Invoke-RestMethod -Method Post -Uri "$base/recommendations/compare" `
  -Headers $headers -ContentType "application/json" `
  -Body (@{query_text="high blood pressure and heart healthy diet"; top_k=3} | ConvertTo-Json)

$compare.cpu.backend
$compare.cpu.elapsed_ms
$compare.gpu_available
$compare.gpu
$compare.message
$compare.cpu.items | Select-Object title, resource_type, score
```

Run a chat/RAG request:

```powershell
$conversation = Invoke-RestMethod -Method Post -Uri "$base/chat/conversations" `
  -Headers $headers -ContentType "application/json" -Body "{}"

$reply = Invoke-RestMethod -Method Post `
  -Uri "$base/chat/conversations/$($conversation.id)/messages" `
  -Headers $headers -ContentType "application/json" `
  -Body (@{content="I have high blood pressure. Suggest relevant videos and doctors."} | ConvertTo-Json)

$reply.provider
$reply.message.content
$reply.sources | Select-Object title, resource_type, website, booking_url
```

## 9. Use a free local LLM with Ollama

There is no truly unlimited free hosted LLM. The no-quota option is a local
model.

1. Install Ollama from `https://ollama.com/download`.
2. Pull a model:

   ```powershell
   ollama pull qwen2.5:7b-instruct
   ```

3. Make sure Ollama is running:

   ```powershell
   ollama serve
   ```

4. Edit `backend/.env`:

   ```text
   LLM_PROVIDER=openai_compatible
   LLM_BASE_URL=http://127.0.0.1:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=qwen2.5:7b-instruct
   ```

5. Stop and restart the backend with `Ctrl+C`, then `.\run-api.ps1`.
6. Run the chat test from step 8. A real provider reply has
   `provider = openai_compatible`.

For the Docker stack, Ollama runs on the host, so use:

```text
LLM_BASE_URL=http://host.docker.internal:11434/v1
```

If Ollama is not running or the model is missing, the app reports
`mock_fallback` instead of crashing.

## 10. Run everything with Docker

Start Docker Desktop first:

```powershell
docker info
```

Then:

```powershell
Copy-Item deploy\.env.production.example .env
```

Edit `.env`:

- `SECRET_KEY` - long random value
- `POSTGRES_PASSWORD` - strong password
- `LLM_*` - optional; use `http://host.docker.internal:11434/v1` for host Ollama
- `API_BIND=127.0.0.1` for local access

Start:

```powershell
docker compose up -d --build
docker compose ps
docker compose logs -f api
```

Check health and the website:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Start-Process http://127.0.0.1:8000/ui/
```

Stop:

```powershell
docker compose down
```

Remove the database volume too (destructive):

```powershell
docker compose down -v
```

## 11. Param Rudra / HPC

Use the full guide in `deploy/README.md`. Short version:

```bash
apptainer build --fakeroot deploy/healthcare.sif deploy/healthcare.def
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export CONTAINER="$PWD/deploy/healthcare.sif"
export ENGINE_DEFAULT_BACKEND=cuda
sbatch --export=ALL hpc/slurm/api_apptainer.slurm
```

Then tunnel to the assigned node:

```bash
ssh -N -L 8000:NODE_HOSTNAME:8000 USER@CLUSTER_LOGIN
```

Verify through the tunnel:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

If the GPU endpoints report CUDA unavailable, check:

```bash
apptainer exec --nv deploy/healthcare.sif \
  python -c "import torch; print(torch.cuda.is_available())"
```

## 12. Common problems

- `Activate.ps1 cannot be loaded`: run the `Set-ExecutionPolicy` command above
  or use `.\.venv\Scripts\python.exe` directly.
- `No module named app`: start with `.\run-api.ps1` from the project root; it
  sets `PYTHONPATH`.
- Port 8000 already in use: `.\run-api.ps1 -Port 8010`.
- `cpp` backend unavailable: build the native engine (step 4) or use `numpy`.
- GPU track says unavailable: expected without an NVIDIA/CUDA GPU and CUDA
  PyTorch. The CPU result is still real.
- Docker command cannot connect: start Docker Desktop and rerun `docker info`.
- Ollama connection fails: check `ollama serve`, `ollama list`, and use
  `host.docker.internal` from inside Docker.
- Chat uses `mock_fallback`: the provider URL/key/model is wrong or the provider
  is down; check the backend log.
- Website shows `API offline` or `/ui/` returns 404: start the API from the
  project root with `.\run-api.ps1`; the `frontend/` folder must exist beside
  `backend/`. In Docker, rebuild the image so `COPY frontend ./frontend` runs.
- Old server process after pulling changes: stop it with `Ctrl+C` and start it
  again so the `/ui/` static mount is registered.
- `error parsing value for field "cors_origins"`: in `backend/.env` the origin
  list must be a JSON array, for example
  `CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]`.

## 13. GitHub push after testing

```powershell
git init
git add .
git status
```

Confirm `.env`, `backend/.env`, `*.db`, `data/uploads/`, `*.sif`, and
`recommendation_engine/cpp/build/` are not staged.

```powershell
git commit -m "feat: healthcare recommendation platform with CPU/GPU window"
git branch -M main
git remote add origin https://github.com/<your-user>/<your-repo>.git
git push -u origin main
```

Never commit API keys, `.env` files, database files, uploads, or generated
Apptainer images.
