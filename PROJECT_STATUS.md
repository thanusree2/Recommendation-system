# PROJECT STATUS

Last updated: 2026-12-14

Legend: `Not started` | `In progress` | `Blocked` | `Completed and tested`

## Phase overview (project-specific plan)

| Phase | Scope | Status |
|------:|-------|--------|
| 0 | Environment inspection, toolchain, architecture, project skeleton | **Completed and tested** |
| 1 | FastAPI foundation, database, authentication, patient profile | **Completed and tested** |
| 2 | Standalone engine: Python sequential, NumPy, C++ | **Completed and tested** |
| 3A | Engine HPC: OpenMP, SIMD, vectorization evidence, benchmarks | **Completed and tested** |
| 3B | Scrapers, OCR, AI/RAG, healthcare recs, trackers/history | **Completed and tested** |
| 4 | Integrate engine with FastAPI + backend API tests | **Completed and tested** |
| 4c | Demo directory, report insights, demo booking flow | **Completed and tested** |
| 5 | Frontend | **Completed and tested** (static Aarogya Marg site at `/ui/`) |
| 6 | Frontend-backend integration + E2E | In progress (API-backed UI implemented; manual browser smoke and automated coverage in progress) |
| 7 | Param Rudra/SLURM + deployment + final documentation | In progress (GPU harness, deployment assets, and SLURM template added; no cluster run) |

## Phase 0 evidence

- Python 3.12.0, venv at `.venv`, dependencies installed and import-verified.
- Portable MinGW-w64 GCC 16.2.0 at `tools/w64devkit`; OpenMP compile+run verified (`threads=12`).
- Node v24.3.0, npm 11.12.1, Git 2.50.0.
- PostgreSQL 18 running but password-auth; SQLite used as local default (switchable via `DATABASE_URL`).
- No CUDA/SYCL (Intel Iris Xe), no Docker daemon, no WSL.

## Phase 1 evidence

- App factory + settings + logging + domain exceptions.
- SQLAlchemy 2.x models: `users`, `patient_profiles`; Alembic initial migration applied.
- PBKDF2-HMAC-SHA256 password hashing; PyJWT HS256 access tokens.
- Endpoints: health, register, login (JSON), OAuth2 token, me, change-password,
  logout, get/update profile.
- Tests: `backend/app/tests` -> **12 passed**.
- Live smoke test: health, register, login, /me all succeeded.

## Phase 2 evidence

- Standalone package `recommendation_engine/` (no web/DB/domain dependencies).
- Common interface `BaseRecommendationEngine.recommend(...)` + registry
  (`python`, `numpy`, `cpp`; aliases `sequential`, `c++`).
- Backends: pure-Python reference, NumPy vectorized (batched, no nÃ—n matrix),
  native C++ sequential (binary stdin/stdout protocol, Windows binary mode fix).
- Validation: zero vectors, NaN/inf, non-numeric, empty input, dimension
  mismatch, duplicate ids, ties, top_k edge cases, min_score, self-exclusion.
- Deterministic ranking: score desc, item_id asc.
- Docs: `docs/RECOMMENDATION_ENGINE.md`.
- Tests: `recommendation_engine/tests` -> **40 passed**; full project
  -> **53 passed**.
- Demo: all three backends return identical Top-3 on the example.

## Phase 3A evidence

- C++ core refactored into `cpp/engine_core.hpp` (shared by backend + benchmark).
- Four native modes/backends: `cpp` (seq), `cpp_omp` (OpenMP), `cpp_simd`
  (`#pragma omp simd`), `cpp_omp_simd` (combined).
- Contiguous row-major embedding buffer for cache locality.
- Native internal compute timing surfaced via `EngineResult.diagnostics`.
- Vectorization verified with `-fopt-info-vec-optimized`: **32-byte (AVX2)
  vectors, unroll factor 4; 17 vectorized lines** in `engine_core.hpp`.
- Benchmark harness writes CSV + metadata to `data/processed/`.
- Measured (n=100k, dim=128): OpenMP up to **3.14x** (8 threads),
  OpenMP+SIMD up to **3.81x** (12 threads); all Top-K results match NumPy.
- Docs: `docs/BENCHMARK_REPORT.md`, updated `docs/RECOMMENDATION_ENGINE.md`.
- Tests: engine **48 passed**, full project **61 passed**.

## Phase 3B evidence

- Engine-side, still domain-independent: `recommendation_engine/embeddings/`
  (offline `HashingTextEmbedder`, optional sentence-transformers) and
  `recommendation_engine/adapters/` (healthcare + e-commerce adapters).
- Unified resource catalog: `resource_sources`, `healthcare_resources`
  (hospital/clinic/doctor/article/nutrition/fitness/video) + `appointments`.
- Migration `d96b4708edcf` adds all Phase 3B tables; applied to `data/dev.db`.
- Healthcare recommendations: `/api/v1/resources`, `/api/v1/recommendations`;
  scores are relevance only; response includes `safety_note`.
- Provenance-aware ingestion: offline HTML fixture scraper, admin-only
  `/api/v1/ingestion/run`, idempotent per source + `external_id`, audit-logged.
- Synthetic demo dataset: 16 rows, all `provenance_status="synthetic_demo"`,
  clearly named "Demo ..."; seeded idempotently.
- OCR/report pipeline: upload PDF/image (size/type/magic validation), PyMuPDF
  text extraction, optional Tesseract fallback, regex parameter extraction with
  `needs_review=True`; owner-scoped `/api/v1/reports`.
- Safety-first symptom screening: 4 urgency levels, emergency red flags take
  precedence, negation handling, specialty + next steps; never a diagnosis.
- AI assistant/RAG: offline mock provider by default (no key/network), optional
  OpenAI-compatible provider, citations from retrieved resources, emergency
  banner prepended; `/api/v1/chat`.
- Trackers (`/trackers` + entries + stats), appointments (`/appointments`), and
  unified `/history` timeline.
- Tests at this point: **120 passed** (50 engine + 70 backend).

## Phase 4 evidence

- Backend uses only the engine's public API via `app/services/engine_service.py`
  (`get_engine`, `EngineConfig`, `EngineResult`); no similarity math in routes.
- `POST /api/v1/recommendations` performs embed -> adapter -> engine -> rank ->
  persist `RecommendationLog`.
- `GET /api/v1/engine/backends` and `POST /api/v1/engine/recommend` expose
  selectable backends (`python`, `numpy`, `cpp`, `cpp_omp`, `cpp_simd`,
  `cpp_omp_simd`).
- Honest fallback: if a native/GPU backend is unavailable the service runs
  NumPy and reports `backend="numpy"`, `requested_backend=...`,
  `fallback_used=true`.
- `cuda` is an optional real PyTorch backend; it raises
  `EngineUnavailableError` when PyTorch/CUDA is absent and never claims GPU
  execution that did not happen.
- API tests cover ranking order, filters, unknown backend, dimension mismatch,
  and CUDA fallback honesty.

## Phase 4b evidence â€” backend hardening

- Added 125 edge/security tests across auth, resources, engine, reports/OCR,
  safety, chat/RAG, trackers, appointments, ingestion, and history.
- Suite at that point: **245 passed** (50 engine + 195 backend).
- Defects found and fixed:
  - `LIKE` wildcards in resource search are now escaped (`\`, `%`, `_`),
    so user input is matched literally.
  - Inactive resources are excluded from list, detail, and type counts.
  - Login runs a dummy PBKDF2 verification for unknown emails to reduce timing
    leakage; emails are stripped/lowercased.
  - Report processing maps `ocr_unavailable*` to `ocr_unavailable` and other
    extraction failures to `failed` instead of conflating them.
  - Ingestion dedupe is scoped per source, so unrelated sources may reuse an
    `external_id` without false skips.
  - Safety negation now respects clause boundaries: "no chest pain but
    difficulty breathing" correctly escalates to emergency.
  - Validation errors containing `inf`/`nan` are sanitised, returning 422
    instead of crashing the default serializer with a 500.
- Documentation added: `docs/API_REFERENCE.md`,
  `docs/BACKEND_ARCHITECTURE.md`, `docs/TESTING.md`,
  `docs/SAFETY_AND_PROVENANCE.md`.

## Phase 4c evidence - demo directory and Swagger flow

- Added `provider_affiliations` and appointment directory fields; migration
  `62b059cf05f2` applied to `data/dev.db` (batch mode for SQLite FK changes;
  existing appointments default to `booking_source="manual"`).
- Demo seed expanded from 16 to **28** resources: 10 synthetic doctors across
  10 specialties, 5 videos, 2 facilities, plus 11 doctor-facility affiliations.
  All names contain "Demo"; booking URLs use `https://example.invalid/...`.
- Seeding is idempotent and available via superuser
  `POST /api/v1/ingestion/seed-demo`; optional development startup seeding via
  `SEED_DEMO_ON_STARTUP=true`. Dev database currently seeded with 28 resources /
  11 affiliations.
- New public directory APIs: `/api/v1/directory/doctors`,
  `/directory/doctors/{id}`, `/directory/specialties`, `/directory/facilities`.
- `POST /api/v1/reports/{id}/insights` returns related specialties, ranked
  suggestions, videos, demo doctors, and demo booking options with safety note
  and disclaimer.
- `POST /api/v1/appointments` accepts `doctor_id` and auto-fills doctor,
  specialty, primary facility, demo booking URL, and
  `booking_source="directory_demo_link"`; non-affiliated facility is rejected.
- Added `backend/app/tests/test_directory_insights.py` (7 tests). Full suite:
  **253 passed** (50 engine + 203 backend).
- Added `docs/SWAGGER_WALKTHROUGH.md` for upload -> insights -> booking
  verification. Updated API/architecture/testing docs.

## Phase 4d evidence - HPC/GPU harness and hospital extraction

- Added `hpc/benchmarks/gpu_benchmark.py` for honest CPU-vs-CUDA comparison:
  CPU float64 reference, CPU float32 precision proxy, and optional CUDA
  float32/float64 with H2D/score/top-k/D2H timings, speedup, top-k match,
  overlap, and score differences.
- Added GPU setup docs for Linux/CUDA nodes, a generic SLURM script, and Param
  Rudra notes. Real GPU timing is **not claimed**: this machine has no CUDA
  device/PyTorch. The optional CUDA backend raises `EngineUnavailableError`
  when CUDA is absent and only reports measured timings when it runs.
- Measured CPU-only quick/full runs written to `data/processed/gpu_benchmark*`;
  summary in `hpc/RESULTS.md`. Full CPU run (n=100,000, dim=128, top-k=10):
  float64 18.217 ms, float32 16.406 ms (1.11x), identical top-10, max score
  difference 5.075e-08.
- Added `backend/app/scrapers/hospital_directory.py` (BeautifulSoup) with
  configurable selectors for name, summary/body, specialty, address, city,
  state, country, contact, website, booking URL, accepting flag, tags, and
  external id.
- Added synthetic fixture `fixtures/demo_hospitals.html` and source
  `demo_hospitals` (3 hospitals, all `synthetic_demo`). Extended
  `ScrapedResource` to persist address/contact/booking URL/accepting flag.
- Added `backend/app/tests/test_hospital_ingestion.py` (4 tests). Full suite:
  **257 passed** (50 engine + 207 backend).
- **No real hospital data has been scraped.** Real deployment requires a licensed
  source, official API, or explicit crawling permission; step-by-step wiring is
  in `docs/HOSPITAL_DATA_INGESTION.md`.

## Phase 4e evidence - CPU/GPU comparison and deployment groundwork

- `cuda` backend is a real optional PyTorch implementation (float32 on GPU),
  not a fake benchmark: it raises `EngineUnavailableError` when PyTorch/CUDA is
  absent and reports only measured timings when CUDA runs.
- Added authenticated `POST /api/v1/engine/compare`, which runs the same query
  on CPU and CUDA, returns both timings and `topk_match`, and returns
  `gpu_available: false` with a reason on CPU-only hosts.
- Added authenticated `POST /api/v1/recommendations/compare`, which ranks the
  real catalog on CPU and CUDA and returns both measured timings plus Top-K
  agreement for CPU/GPU comparison.
- Added public `GET /api/v1/engine/performance`, reading the HPC benchmark
  CSV/JSON so a performance view can display measured CPU vs GPU numbers and
  precision differences.
- RAG now exposes `resource_type`, `website`, and `booking_url` on cited sources
  and prompts a configured real provider to give condition-relevant
  suggestions and cite video/doctor resources without inventing links.
- Added deployment assets: `Dockerfile`, `docker-compose.yml` (PostgreSQL +
  API + optional Caddy TLS), `deploy/entrypoint.sh`, Caddyfile, production env
  template, Apptainer GPU image definition, cloud/HPC guide, and `hpc/slurm/api_apptainer.slurm`.
- Added `docs/LLM_PROVIDER_SETUP.md` with OpenAI/OpenRouter/Ollama settings,
  privacy limits, testing, and fallback behavior.
- Added `docs/RUNBOOK.md` with end-to-end Windows commands for setup, engine
  demo/benchmarks, backend, UI, LLM, Docker, HPC, troubleshooting, and GitHub.
- Tests: **262 passed** (50 engine + 212 backend). Docker image and real
  cloud/GPU deployment were not executed on this Windows machine.

## Known limitations / decisions

- Local DB defaults to SQLite because the installed PostgreSQL requires a password
  not available to the assistant. PostgreSQL is supported via `DATABASE_URL`.
- Logout is client-side (stateless JWT); no token revocation list yet.
- No refresh tokens yet.
- OCR for images/scanned PDFs needs Tesseract installed; text PDFs work without it.
- Default embeddings are offline hashing vectors; sentence-transformers is optional.
- Default LLM provider is `mock`; no API key is stored or required.
- Real scraping sources must be configured with license/attribution and default to
  `unverified`; enabled sources are `demo_html` and `demo_hospitals`, both
  synthetic. No real hospital/provider data has been extracted.
- CUDA/SYCL and Param Rudra/SLURM execution are not available on this machine;
  the CUDA backend, GPU benchmark harness, deployment assets, and SLURM
  template exist, but no GPU/cluster run is claimed.
- Safety screening is deterministic and rule-based (English phrases), not a
  clinically validated triage model; it cannot catch every paraphrase.
- Demo directory data, schedules, and booking URLs are synthetic placeholders.
  The appointment endpoint creates a local record/deep link only; it does not
  check live availability, confirm bookings, or contact providers. Real data is
  deferred until the user confirms requirements with their mentor.
- `pytest-cov` is not installed, so no coverage percentage is reported.
- The website is a static vanilla HTML/CSS/JS demo in `frontend/`, served by
  FastAPI at `/ui/`. It needs no Node build step and talks to the same-origin
  API. HPC deployment (Phase 7) has harness, templates, and container assets
  but no Param Rudra execution yet.



