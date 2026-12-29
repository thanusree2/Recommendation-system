# Backend Architecture

The backend is a FastAPI application that turns healthcare catalog text and
symptom/report inputs into **relevance-ranked, clearly labelled** results. It
owns HTTP, persistence, safety screening, ingestion, and orchestration. It never
re-implements similarity math: ranking is delegated to the standalone
`recommendation_engine` package.

## Layout

```
backend/
├── app/
│   ├── main.py                 app factory, lifespan, CORS, error handlers
│   ├── api/
│   │   ├── deps.py             DbSession / CurrentUser / SuperUser
│   │   ├── router.py           aggregates all route modules
│   │   └── routes/             auth, profile, resources, recommendations,
│   │                           engine, ingestion, reports, directory,
│   │                           assessments, chat, trackers, appointments,
│   │                           history, health
│   ├── core/                   config, security, exceptions, logging
│   ├── database/               Base, session, init_db
│   ├── models/                 SQLAlchemy 2.x ORM models
│   ├── schemas/                Pydantic request/response models
│   ├── services/               business logic + orchestration
│   ├── ocr/                    PDF/image extraction + lab parser
│   ├── ai/                     LLM providers + RAG composition
│   ├── scrapers/               source contracts, HTML scrapers, registry,
│   │                           synthetic seed data
│   └── tests/                  pytest suite
├── alembic/                    migrations
└── alembic.ini
recommendation_engine/          reusable engine (no FastAPI/DB imports)
frontend/                       static Aarogya Marg website, mounted at /ui/
```

## Layers and rules

| Layer | Responsibility | Must not |
|-------|----------------|----------|
| Routes | HTTP shape, auth dependency, status codes | Contain similarity math or raw SQL |
| Services | Validation, ownership, persistence, orchestration | Depend on FastAPI request objects |
| Models | Schema and relationships | Contain business decisions |
| Schemas | Input constraints and output contracts | Access the DB |
| Core | Settings, security primitives, domain errors | Know about routes |
| Engine | Numeric ranking only | Import app/DB/web code |

Routes depend inward: `routes → services → models/database`. Domain errors are
raised as `AppError` subclasses (`ValidationError`, `AuthenticationError`,
`ForbiddenError`, `NotFoundError`, `ConflictError`) and mapped centrally to
`{"detail", "code"}` JSON by `main.py`.

## Request lifecycle

1. `main.create_app()` registers CORS, the `AppError` handler, and a
   `RequestValidationError` handler that sanitises `inf`/`nan` so 422 responses
   always serialise. It mounts `frontend/` with `StaticFiles(html=True)` at
   `/ui`, after the API router, so `/ui/app.js` and `/ui/styles.css` are served
   same-origin with the JSON API.
2. `DbSession` dependency yields a SQLAlchemy session and closes it after the
   response.
3. `CurrentUser` decodes the JWT, loads the user, and rejects missing/inactive
   users with 401. `SuperUser` additionally requires `is_superuser`.
4. The route validates input through Pydantic and calls a service.
5. The service commits and returns ORM objects; the route serialises them.

Lifespan startup creates the upload directory, optionally creates tables
(`AUTO_CREATE_TABLES=true`), optionally seeds the synthetic demo directory
(`SEED_DEMO_ON_STARTUP=true`, non-production only), and warns if the development
secret is used in production. Seeding is idempotent and also available to
superusers via `POST /api/v1/ingestion/seed-demo`.

## Authentication and security

- Passwords: PBKDF2-HMAC-SHA256, 390,000 iterations, random salt, encoded as
  `pbkdf2_sha256$iterations$salt$hash`.
- Tokens: PyJWT HS256, `sub` = user id, `type = "access"`, configurable expiry.
- Login errors are deliberately generic ("Invalid email or password") to avoid
  account enumeration. Emails are stripped/lowercased before lookup.
- Unknown-email logins still perform a PBKDF2 verification against a cached
  dummy hash, reducing timing differences between "no user" and "wrong
  password".
- Malformed/unsupported stored hashes fail closed (`verify_password` returns
  `False`) instead of raising.
- Tokens with wrong signature, expiry, or non-access `type` are rejected.
- Owner-scoped queries always include `user_id`; foreign objects return 404.
- Logout is stateless: the client discards the JWT. There is no revocation list
  or refresh token yet.

## Data model

| Table | Purpose |
|-------|---------|
| `users` | Account, hashed password, active/superuser flags |
| `patient_profiles` | One profile per user (DOB, preferences, history, consent) |
| `resource_sources` | Provenance container (type, license, attribution) |
| `healthcare_resources` | Unified catalog + embedding + provenance + active flag + demo booking fields |
| `provider_affiliations` | Doctor -> hospital/clinic links, department, primary flag, demo schedule |
| `appointments` | User-entered or directory-linked appointment records/external links |
| `medical_reports` | Upload metadata, status, raw text |
| `extracted_parameters` | Parsed lab values with confidence + `needs_review` |
| `symptom_assessments` | Symptom inputs and safety triage output |
| `recommendation_logs` | Query, backend, results, safety note, latency |
| `chat_conversations`, `chat_messages` | Assistant threads + citations |
| `trackers`, `tracker_entries` | User health measurements |
| `audit_logs` | Accountability for privacy-sensitive actions |

Embeddings are stored as JSON float lists with `embedding_model` and
`embedding_dim`. This works on SQLite and PostgreSQL without extensions, at the
cost of not being index-searchable in SQL. Ranking happens in the engine, not in
the database.

Migrations: `backend/alembic/versions/`. Current head is
`62b059cf05f2` (Phase 4c directory/bookings) on top of `d96b4708edcf`
(Phase 3B tables) and `badb9818cb6e` (users/profiles). The 4c migration uses
Alembic batch mode for SQLite when adding appointment foreign keys and defaults
existing rows to `booking_source="manual"`.

## Recommendation flow

```
query_text
  → embedding service (cached HashingTextEmbedder or SentenceTransformer)
  → load active resources (+ optional type filter)
  → refresh stale/missing embeddings (model or dimension changed)
  → HealthcareAdapter → engine Candidates
  → EngineService.run(backend, metric, top_k)
  → map scores back to resources → RecommendationResponse
  → persist RecommendationLog
```

- `EngineService` uses only the engine's public API (`get_engine`,
  `EngineConfig`, `EngineResult`).
- If a requested backend is unavailable (e.g. C++ binary missing, `cuda`), it
  runs NumPy and reports `backend="numpy"`, `requested_backend=<requested>`,
  `fallback_used=true`. It never claims native/GPU execution that did not
  happen.
- `diagnostics` surfaces engine-side `compute_ms`, `threads`, and `mode` for
  native backends; the CUDA backend reports H2D/compute/D2H and GPU name only
  after real CUDA execution.
- Scores are relevance, not risk or diagnosis; every response carries
  `safety_note`.
- Catalog search escapes `\`, `%`, and `_` in `LIKE` patterns so user input is
  matched literally, and inactive resources are excluded from list/detail/types.
- `POST /api/v1/engine/compare` runs NumPy and CUDA on the same payload for
  CPU/GPU comparison. `GET /api/v1/engine/performance` serves the measured
  HPC benchmark artifact; it never invents missing GPU rows.
- Chat sources expose `resource_type`, `website`, and `booking_url` so clients
  such as the `/ui/` website can render suggestions, videos, and doctor
  resources. A configured
  real LLM is instructed to cite only those resources.
- Deployment uses `Dockerfile`, `docker-compose.yml` (PostgreSQL + API +
  optional Caddy TLS), and `hpc/slurm/api_apptainer.slurm`; see `deploy/README.md`.

See `docs/RECOMMENDATION_ENGINE.md` for engine internals and
`docs/BENCHMARK_REPORT.md` for measured speedups.

## Ingestion flow

```
scraper.fetch() → ScrapedResource[]
  → validate external_id + non-blank title
  → dedupe by (source_id, external_id)
  → optional embedding
  → insert HealthcareResource (default provenance "unverified")
  → commit + audit "ingestion.run"
```

Deduplication is scoped per source so two different sources may legitimately use
the same external id. Re-running a source is idempotent (`skipped` increments).
Enabled sources are two offline synthetic fixtures: `demo_html` (articles) and
`demo_hospitals` (hospital directory fields). Real sources must set
license/attribution and should keep `unverified` provenance.

`HospitalDirectoryScraper` extends the same flow with configurable CSS selectors
for name, summary/body, specialty, address, city, state, country, contact,
website, booking URL, accepting-new-patients flag, tags, and external id. The
bundled `DemoHospitalScraper` is synthetic only. See
`docs/HOSPITAL_DATA_INGESTION.md` for the real-source checklist.

## OCR / report flow

```
upload → size + MIME + magic-byte validation
  → sanitise filename, store as UUID
  → PDF: PyMuPDF text extraction
  → image (or text-less PDF): Tesseract OCR if available
  → regex lab-parameter parser (needs_review=True)
  → persist status: processed | ocr_unavailable | failed
```

Extraction errors are mapped honestly: missing Tesseract is `ocr_unavailable`;
an unexpected crash is `failed` with `processing_failed: ...`, never silently
mislabelled. Text-PDF parameters use confidence 0.8, OCR uses 0.6.

## Directory and report insights

`DirectoryService` queries the same `healthcare_resources` table for
`resource_type="doctor"` and for hospitals/clinics, using
`provider_affiliations` to expose departments and schedules. A small
keyword -> specialty map aids navigation from report values or conditions; it
is explicitly not a diagnosis or clinical coding system. All shown providers,
facilities, schedules, and booking URLs are `synthetic_demo` placeholders.

`InsightsService` builds a query from the owner's extracted report parameters,
reuses the normal recommendation path for ranked educational items, selects
`resource_type="video"` results, maps specialties, and attaches up to three demo
doctors/bookings. The response always carries a safety note and a disclaimer
that no real booking occurred.

`AppointmentService` accepts a manual `provider_name` or a demo `doctor_id`.
With `doctor_id` it validates the doctor, resolves the primary (or explicitly
requested) affiliation, auto-fills name/specialty/facility, and copies the demo
booking URL. This is still a local record/deep link, not live availability or
confirmation.

## Safety and chat

`SafetyService` performs deterministic, explainable triage (red flags,
negation-aware clause matching, severity escalation, specialty suggestion) and
returns urgency, concerns, next steps, and disclaimers. It is not an ML
diagnosis model.

`ChatService` retrieves resources through the same recommendation path, builds a
prompt via `RagService`, and calls the configured LLM provider. The default
`MockLLMProvider` is offline and deterministic. A configured OpenAI-compatible
provider is prompted to give condition-relevant suggestions and cite video or
doctor resources from the retrieved context, without inventing titles/links. If
it fails, `RagService` falls back to the mock and reports
`provider="mock_fallback"`. Emergency warnings are prepended to replies. With no
matching resources, the assistant says so rather than inventing content. See
`docs/LLM_PROVIDER_SETUP.md`.

## Configuration

Settings come from environment variables and `backend/.env` (see
`backend/.env.example`).

| Variable | Default | Notes |
|----------|---------|-------|
| `ENVIRONMENT` | `development` | `production`/`prod` enables production checks |
| `SECRET_KEY` | dev insecure value | **Must** be changed for real use |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | JWT lifetime |
| `DATABASE_URL` | SQLite `data/dev.db` | PostgreSQL supported |
| `AUTO_CREATE_TABLES` | `true` | Prefer Alembic in production |
| `SEED_DEMO_ON_STARTUP` | `false` | Seed synthetic directory on dev startup |
| `CORS_ORIGINS` | localhost:5173 | Comma-separated list |
| `UPLOAD_DIR` | `data/uploads` | Report storage |
| `MAX_UPLOAD_MB` | `10` | Upload limit |
| `ENGINE_DEFAULT_BACKEND` | `numpy` | Default ranking backend |
| `ENGINE_CPP_BINARY` | `recommendation_engine/cpp/build/recommend.exe` | Native binary |
| `EMBEDDING_PROVIDER` | `hashing` | `hashing` or `sentence_transformers` |
| `EMBEDDING_DIMENSION` | `256` | Hashing vector size |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Used by sentence-transformers |
| `LLM_PROVIDER` | `mock` | `mock` or `openai_compatible` |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | unset / `gpt-4o-mini` | Optional provider |
| `TESSERACT_CMD` | unset | Explicit OCR binary path |
| `LOG_LEVEL` | `INFO` | Logging threshold |

## Design decisions and trade-offs

- **Standalone engine.** Keeps HPC code reusable and testable without a web
  stack; the backend integrates through one service.
- **One unified catalog table.** The healthcare adapter only needs type, text,
  and ids; this keeps the engine domain-agnostic. Specialised columns can be
  added later without changing the engine.
- **Embeddings in JSON.** Simple across SQLite/PostgreSQL; not indexed. At this
  scale ranking is fast; a vector database can replace it later.
- **Synchronous report processing.** Simple and predictable for the demo; a
  background worker/queue is the next step for large uploads.
- **Per-source dedupe.** Prevents false "already exists" skips across unrelated
  sources.
- **Honest fallback.** Degraded performance is acceptable; misreporting a GPU or
  native run is not.
- **Safety by rules, not model output.** Deterministic, auditable, and easy to
  test; emergency rules override every lower urgency.
- **Stateless auth.** No server-side token store yet; this avoids state but also
  means no revocation/refresh.

## Extension points

- Add an engine backend: implement `BaseRecommendationEngine`, register it, and
  test cross-backend agreement.
- Add a scraper: subclass `BaseScraper`, set license/attribution, register it in
  `app/scrapers/registry.py`.
- Add a resource type: extend `ResourceType` and the adapter if needed.
- Replace embeddings: configure `EMBEDDING_PROVIDER` or add a provider behind
  `EmbeddingService`.
- Replace the LLM: implement a provider with `.name` and `.generate(...)`.
- Swap the database: set `DATABASE_URL` and run Alembic.
