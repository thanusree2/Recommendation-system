# API Reference

Base URL (local): `http://127.0.0.1:8000`

All application endpoints live under `/api/v1`. Interactive docs are served at
`/docs` (Swagger UI) and the schema at `/openapi.json`. The static website is
served at `/ui/`; the root endpoint lists it as `"ui": "/ui/"`.

Start the server from the project root:

```powershell
.\run-api.ps1
```

The script sets `PYTHONPATH` to both `backend/` and the project root so the
standalone `recommendation_engine` package is importable. It listens on
`http://127.0.0.1:8000`; use `-Port 8010` or `-NoReload` if needed.

Swagger groups endpoints in workflow order: `root`, `health`, `auth`, `profile`,
`documents`, `resources`, `directory`, `recommendations`, `assessments`,
`chat`, `trackers`, `appointments`, `history`, `engine`, `ingestion`.

## Authentication

Protected endpoints expect a bearer token:

```http
Authorization: Bearer <access_token>
```

Get a token from `POST /api/v1/auth/login` (JSON) or `POST /api/v1/auth/token`
(OAuth2 password form, used by Swagger UI). Tokens are stateless JWTs; logout is
client-side. The default lifetime is 60 minutes (`ACCESS_TOKEN_EXPIRE_MINUTES`).

## Errors

Domain errors use a stable envelope:

```json
{"detail": "Resource not found", "code": "not_found"}
```

| Status | Code | Meaning |
|-------:|------|---------|
| 400 | `app_error` | Generic domain error |
| 401 | `authentication_error` | Missing/invalid/expired token, bad credentials |
| 403 | `forbidden` | Authenticated but not allowed (e.g. superuser-only) |
| 404 | `not_found` | Missing resource, or not owned by the caller |
| 409 | `conflict` | Duplicate email / conflicting state |
| 422 | - | Pydantic/FastAPI validation error (`detail` is a list) |
| 500 | - | Unexpected server error |

Owner-scoped endpoints return **404** (not 403) for another user's object so the
existence of the object is not leaked.

`inf`/`nan` in JSON payloads are rejected with 422; the validation handler
sanitises those values so the error response itself is always serialisable.

## Endpoint summary

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/health` | - | Liveness |
| GET | `/health/db` | - | Database reachability |
| POST | `/auth/register` | - | Create account |
| POST | `/auth/login` | - | JSON login → token |
| POST | `/auth/token` | - | OAuth2 form login |
| GET | `/auth/me` | user | Current account |
| POST | `/auth/change-password` | user | Change password |
| POST | `/auth/logout` | user | No-op acknowledgement |
| GET | `/profile` | user | Get/create patient profile |
| PUT | `/profile` | user | Replace profile fields |
| GET | `/resources` | - | Search/filter catalog |
| GET | `/resources/types` | - | Counts per resource type |
| GET | `/resources/{id}` | - | Resource detail |
| GET | `/directory/doctors` | - | Demo doctors + filters |
| GET | `/directory/doctors/{id}` | - | Doctor + facility affiliations |
| GET | `/directory/specialties` | - | Doctor counts by specialty |
| GET | `/directory/facilities` | - | Demo hospitals/clinics |
| POST | `/recommendations` | user | Healthcare recommendations |
| POST | `/recommendations/compare` | user | Catalog ranking on CPU and CUDA |
| GET | `/engine/backends` | - | Available engine backends |
| POST | `/engine/recommend` | user | Rank raw embeddings |
| POST | `/engine/compare` | user | Same ranking on CPU and CUDA, if available |
| GET | `/engine/performance` | - | Latest CPU/GPU benchmark artifact |
| GET | `/ingestion/sources` | - | Registered scraper sources |
| POST | `/ingestion/run` | superuser | Run ingestion |
| POST | `/ingestion/seed-demo` | superuser | Idempotently seed demo directory |
| POST | `/reports` | user | Upload + process report |
| GET | `/reports` | user | List own reports |
| GET | `/reports/{id}` | user | Report detail |
| POST | `/reports/{id}/insights` | user | Suggestions, videos, doctors, bookings |
| DELETE | `/reports/{id}` | user | Delete report + file |
| POST | `/assessments` | user | Symptom assessment |
| GET | `/assessments` | user | Own assessments |
| GET | `/assessments/{id}` | user | Assessment detail |
| POST | `/chat/conversations` | user | Create conversation |
| GET | `/chat/conversations` | user | List conversations |
| GET | `/chat/conversations/{id}` | user | Conversation + messages |
| DELETE | `/chat/conversations/{id}` | user | Delete conversation |
| POST | `/chat/conversations/{id}/messages` | user | Send message (RAG reply) |
| POST | `/trackers` | user | Create tracker |
| GET | `/trackers` | user | List trackers |
| GET | `/trackers/{id}` | user | Tracker detail |
| PATCH | `/trackers/{id}` | user | Update tracker |
| DELETE | `/trackers/{id}` | user | Delete tracker |
| POST | `/trackers/{id}/entries` | user | Add measurement |
| GET | `/trackers/{id}/entries` | user | List measurements |
| DELETE | `/trackers/{id}/entries/{entry_id}` | user | Delete measurement |
| GET | `/trackers/{id}/summary` | user | Statistics |
| POST | `/appointments` | user | Create manual/directory-linked appointment record |
| GET | `/appointments` | user | List appointments |
| GET | `/appointments/{id}` | user | Appointment detail |
| PATCH | `/appointments/{id}` | user | Update appointment |
| DELETE | `/appointments/{id}` | user | Delete appointment |
| GET | `/history` | user | Unified activity timeline |

## Auth examples

```http
POST /api/v1/auth/register
Content-Type: application/json

{"email": "patient@example.com", "password": "StrongPass123", "full_name": "Pat"}
```

```json
{"id": 1, "email": "patient@example.com", "full_name": "Pat",
 "is_active": true, "is_superuser": false, "created_at": "..."}
```

```http
POST /api/v1/auth/login
Content-Type: application/json

{"email": "patient@example.com", "password": "StrongPass123"}
```

```json
{"access_token": "<jwt>", "token_type": "bearer", "expires_in": 3600}
```

`POST /auth/change-password` body: `current_password`, `new_password`
(min 8 chars). A wrong current password returns 401.

## Resources

`GET /api/v1/resources` query parameters:

| Param | Notes |
|-------|-------|
| `resource_type` | `hospital`, `clinic`, `doctor`, `article`, `nutrition`, `fitness`, `video` |
| `q` | Case-insensitive search; `%` and `_` are treated literally |
| `city` | Case-insensitive exact city match |
| `language` | Language code, e.g. `en` |
| `limit` | 1–200 (default 50) |
| `offset` | ≥ 0 |

Inactive resources (`is_active=false`) are excluded from listing, detail, and
counts. Response: `{"count": n, "items": [ResourceRead...]}`.

`GET /resources/types` returns
`{"total": 28, "counts": [{"resource_type": "article", "count": 5}, ...]}` for
the seeded demo catalog (10 doctors, 5 videos, 2 facilities, 11 other items).

## Directory (synthetic demo)

All directory rows are `synthetic_demo`; names contain "Demo" and booking links
use `https://example.invalid/...`. No real provider is represented.

| Endpoint | Notes |
|----------|-------|
| `GET /directory/doctors` | `specialty`, `condition`, `city`, `language`, `hospital_id`, `limit` (1-100), `offset` |
| `GET /directory/doctors/{id}` | Doctor detail with facility affiliations |
| `GET /directory/specialties` | `specialty` + `doctor_count` |
| `GET /directory/facilities` | Hospitals/clinics + `doctor_count`, `accepting_new_patients` |

`condition` is a navigation heuristic: it searches title/summary/body and maps
keywords such as `diabetes`, `asthma`, `creatinine`, or `hemoglobin` to a
specialty. It is **not** a diagnosis or clinical coding system.

```json
{
  "count": 1,
  "items": [{
    "id": 17, "name": "Dr. Demo Kapoor", "specialty": "Endocrinology",
    "city": "Pune", "language": "en",
    "booking_url": "https://example.invalid/demo/booking/demo-doctor-endocrinology",
    "accepting_new_patients": true,
    "affiliations": [{
      "facility": {"id": 1, "name": "Demo General Hospital",
                   "resource_type": "hospital", "city": "Pune"},
      "department": "Endocrinology", "role": "Consultant",
      "is_primary": true, "schedule_notes": "Mon/Thu, 11:00-14:00 (demo schedule)"
    }]
  }]
}
```

`POST /ingestion/seed-demo` (superuser) re-runs seeding idempotently and returns
`created_resources`, `created_affiliations`, `total_resources`, and
`total_affiliations`. `SEED_DEMO_ON_STARTUP=true` seeds on development startup.

## Recommendations

```http
POST /api/v1/recommendations
Authorization: Bearer <token>

{"query_text": "heart healthy diet and blood pressure",
 "resource_type": "article", "top_k": 5,
 "backend": "cpp_omp", "metric": "cosine"}
```

| Field | Notes |
|-------|-------|
| `query_text` | 1–2000 chars, must not be blank |
| `resource_type` | Optional filter |
| `top_k` | 1–50 (default 5) |
| `backend` | Optional; default `ENGINE_DEFAULT_BACKEND` |
| `metric` | `cosine` (default) or `dot` |

Response highlights:

```json
{
  "query": "heart healthy diet and blood pressure",
  "backend": "numpy",
  "requested_backend": "cpp_omp",
  "fallback_used": true,
  "metric": "cosine",
  "count": 3,
  "items": [
    {"resource_id": 6, "title": "Heart-Healthy Eating Basics",
     "resource_type": "nutrition", "summary": "Simple food choices ...",
     "specialty": "Nutrition", "website": null,
     "source_name": "Synthetic demo dataset (not medical advice)",
     "provenance_status": "synthetic_demo", "language": "en",
     "score": 0.42, "why": "Shares terms with your query: heart, healthy, diet"}
  ],
  "safety_note": "Recommendations reflect text similarity only and are not medical advice or a diagnosis.",
  "elapsed_ms": 1.9,
  "diagnostics": {"compute_ms": 0.2, "threads": 12, "mode": "omp"}
}
```

Scores are **relevance only**. `fallback_used=true` means the requested backend
was unavailable and NumPy ran instead. `cuda` always falls back honestly.

`POST /api/v1/recommendations/compare` (auth required) takes
`{"query_text": "...", "resource_type": null, "top_k": 5, "metric": "cosine"}`
and runs the same catalog ranking on NumPy (CPU) and CUDA (GPU). Response:

```json
{
  "query": "high blood pressure and heart healthy diet",
  "gpu_available": false,
  "requested_gpu_backend": "cuda",
  "topk_match": null,
  "message": "CUDA backend requires PyTorch ...",
  "cpu": { "...same shape as RecommendationResponse...": true },
  "gpu": null,
  "safety_note": "...not a medical diagnosis..."
}
```

On a CUDA host both `cpu` and `gpu` are populated and `topk_match` reports
whether the ranked resource ids agree. No GPU timing is fabricated on a
CPU-only host.

Clients can call this endpoint directly or through Swagger.

## Engine (raw embeddings)

`GET /api/v1/engine/backends` →
`{"available": ["python","numpy","cpp","cpp_omp","cpp_simd","cpp_omp_simd","cuda"], "default": "numpy"}`.

```http
POST /api/v1/engine/recommend
Authorization: Bearer <token>

{"query_embedding": [1.0, 0.0, 0.0],
 "candidates": [
   {"item_id": "a", "embedding": [1.0, 0.0, 0.0], "metadata": {}},
   {"item_id": "b", "embedding": [0.0, 1.0, 0.0]}
 ],
 "top_k": 5, "backend": "numpy", "metric": "cosine"}
```

Validation: non-empty query and candidates, consistent dimensions, `top_k`
1-100, unique `item_id`s. Zero vectors score `0.0`. Ties break by `item_id`
ascending. Response includes `dimension`, `num_candidates`, `elapsed_ms`,
`diagnostics`, and `recommendations` (`item_id`, `score`, `metadata`).

`POST /api/v1/engine/compare` accepts the same payload without `backend` and
returns `cpu`, optional `gpu`, `gpu_available`, `requested_gpu_backend`, and
`topk_match`. On a CPU-only host `gpu` is `null`, `gpu_available` is `false`,
and `message` explains why. This endpoint is intended for the recommendation
window that displays CPU vs GPU timing; it never fabricates GPU execution.
Requires authentication.

`GET /api/v1/engine/performance` reads
`data/processed/gpu_benchmark.csv` and `gpu_benchmark_meta.json` (written by
`hpc/benchmarks/gpu_benchmark.py`) and returns `available`, `gpu_available`,
`generated_at`, `dataset`, `environment`, and per-row timings (`h2d_ms`,
`score_ms`, `topk_ms`, `d2h_ms`, `total_ms`, `speedup_vs_cpu_f64`,
`topk_match`, score differences). It is public read-only diagnostics. If the
artifact is missing it returns `available: false` with a run instruction.

## Ingestion (admin)

`GET /api/v1/ingestion/sources` lists source metadata (name, type, base URL,
license, attribution, notes).

```http
POST /api/v1/ingestion/run
Authorization: Bearer <superuser-token>

{"source": "demo_html", "embed": true}
```

```json
{"source": "demo_html", "seen": 2, "created": 2, "skipped": 0,
 "errors": [], "embedding_model": "hashing-v1-256"}
```

Deduplication is per source + `external_id`; re-running is idempotent. Each run
writes an `ingestion.run` audit record. Unknown sources return 404.

Registered demo sources:

- `demo_html` - 2 synthetic article cards
- `demo_hospitals` - 3 synthetic hospital cards with address, contact, website,
  booking URL, and accepting-new-patients fields

```http
POST /api/v1/ingestion/run
Authorization: Bearer <superuser-token>

{"source": "demo_hospitals", "embed": true}
```

```json
{"source": "Demo Hospital Directory (synthetic)", "seen": 3, "created": 3,
 "skipped": 0, "errors": [], "embedding_model": "hashing-v1-256"}
```

The hospital parser is `backend/app/scrapers/hospital_directory.py`. It is
synthetic by default and configurable for a licensed/permitted source. See
`docs/HOSPITAL_DATA_INGESTION.md`.

## Documents (reports)

Swagger displays these endpoints under the `documents` tag.

`POST /api/v1/reports` is `multipart/form-data` with a `file` field. Accepted:
PDF (`application/pdf`, `%PDF` magic) and PNG/JPEG images. Size limit defaults
to 10 MB (`MAX_UPLOAD_MB`).

Report status values:

- `processed` — text extracted (and parameters parsed if present)
- `ocr_unavailable` — image/scanned PDF needs Tesseract, which is not installed
- `failed` — extraction crashed; `error_message` explains why

```json
{
  "id": 1, "filename": "labs.pdf", "mime_type": "application/pdf",
  "file_size": 12345, "status": "processed", "ocr_used": false,
  "error_message": null, "uploaded_at": "...", "processed_at": "...",
  "parameter_count": 3, "raw_text": "HbA1c: 6.4 %\n...",
  "parameters": [
    {"id": 1, "test_name": "HbA1c", "value": "6.4", "unit": "%",
     "reference_range": null, "parameter_date": null,
     "confidence": 0.8, "needs_review": true}
  ],
  "safety_note": "Extracted values are automated suggestions ..."
}
```

Text-PDF parameters get confidence `0.8`; OCR gets `0.6`; all are
`needs_review=true`. Filenames are sanitised (directory components removed) and
files are stored under `data/uploads/` with UUID names. Lists are newest first.
Deleting a missing/foreign report returns 404.

## Report insights

`POST /api/v1/reports/{id}/insights?top_k=6` (owner-only) turns the extracted
report text into:

- `related_specialties` - keyword/navigation hints (e.g. HbA1c -> Endocrinology)
- `suggestions` - relevance-ranked catalog items (same engine; score is
  relevance, not risk)
- `videos` - subset of suggestions with `resource_type="video"`
- `doctors` - up to 3 demo doctors for the mapped specialties
- `bookings` - doctor/facility summary + demo `booking_url`; nothing is booked
- `safety_note`, `disclaimer`, `query_used`, `status`

`top_k` is 1-20 (default 6). Owner scoping returns 404 for another user's
report. See `docs/SWAGGER_WALKTHROUGH.md` for a full click-by-click flow.

## Assessments

```http
POST /api/v1/assessments
Authorization: Bearer <token>

{"symptoms_text": "fever and sore throat", "duration": "2 days",
 "severity": "moderate", "frequency": null,
 "associated_symptoms": null, "history": null}
```

Response includes `urgency` (`low|moderate|high|emergency`), `concerns`,
`recommended_specialty`, `next_steps`, `emergency_warning`, `disclaimer`, and
`created_at`. Emergency red flags take precedence; a supplied `severity` can
escalate but never lower urgency. See `SAFETY_AND_PROVENANCE.md`.

## Chat

Create a conversation (`{}` or `{"title": "..."}`), then send messages:

```http
POST /api/v1/chat/conversations/1/messages
Authorization: Bearer <token>

{"content": "What foods help lower blood pressure?"}
```

```json
{
  "conversation_id": 1, "provider": "mock", "urgency": "low",
  "emergency_warning": null, "disclaimer": "...not a diagnosis...",
  "message": {"id": 2, "role": "assistant", "content": "...",
              "sources": [{"resource_id": 4, "title": "...",
                           "resource_type": "article",
                           "source_name": "...", "provenance_status": "synthetic_demo",
                           "website": null, "booking_url": null,
                           "score": 0.38, "why": "..."}],
              "created_at": "..."},
  "sources": [ ...same list... ]
}
```

`provider` is `mock` by default, `openai_compatible` when configured, or
`mock_fallback` if the configured provider fails. A configured real provider is
prompted to give condition-relevant suggestions and to cite video/doctor
resources from the retrieved context; it must not invent them. Sources expose
`resource_type`, `website`, and `booking_url` so API clients can render
suggestion/video/doctor sections. See `LLM_PROVIDER_SETUP.md`. A default title
is the first 60 characters of the first message. With an empty catalog the
assistant says it could not find matching resources rather than inventing any.

## Trackers

Create with `tracker_type` (normalised to a lowercase slug: spaces/hyphens
become `_`; must start with a letter), optional `unit`, `target`.
Measurements: `{"value": 71.2, "note": "...", "recorded_at": "ISO-8601"}`
(`recorded_at` defaults to now; values must be finite numbers).

- Entries: newest `recorded_at` first, then highest id; `limit` 1–500.
- Summary: `count`, `average`, `minimum`, `maximum`, `latest_value`,
  `latest_recorded_at` (nulls when empty).
- `PATCH` accepts `unit`, `target`, `is_enabled`; explicit `null` clears
  `unit`/`target`, while a null `is_enabled` is ignored.

## Appointments

Create with either `provider_name` (manual) or `doctor_id` (demo directory).
Optional `resource_id`, `facility_id`, `scheduled_at`, `external_url`, `notes`.
When `doctor_id` is supplied, the backend auto-fills the doctor name, specialty,
primary facility, demo booking URL, and sets
`booking_source="directory_demo_link"`; a non-affiliated `facility_id` returns
422. IDs must be positive; `0` is rejected with 422. Omit unused optional IDs
instead of sending `0`. `status` starts as `planned`; `PATCH` accepts `provider_name`,
`scheduled_at`, `status` (`planned|completed|cancelled`), `external_url`,
`notes`. Null `provider_name`/`status` are ignored; null `scheduled_at` clears
it. Linking a missing resource/doctor returns 404. Lists are newest first.
No real provider is contacted and no appointment is confirmed.

## History

`GET /api/v1/history?limit=50` merges the caller's assessments,
recommendations, reports, appointments, and tracker entries into one timeline,
sorted by `occurred_at` descending. `limit` is 1–200 (default 50).

```json
{"count": 3, "items": [
  {"event_type": "tracker", "reference_id": 7, "title": "weight: 71.2 kg",
   "detail": "morning", "occurred_at": "..."},
  {"event_type": "appointment", "reference_id": 2,
   "title": "Appointment: Demo Clinic", "detail": "planned", "occurred_at": "..."},
  {"event_type": "assessment", "reference_id": 1,
   "title": "Symptom assessment", "detail": "moderate urgency", "occurred_at": "..."}
]}
```
