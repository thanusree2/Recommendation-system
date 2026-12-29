# Testing Guide

The project uses `pytest`. All tests are deterministic and run offline.

```powershell
# Everything (engine + backend)
.\.venv\Scripts\python.exe -m pytest

# Quiet
.\.venv\Scripts\python.exe -m pytest -q

# One directory / file / test
.\.venv\Scripts\python.exe -m pytest recommendation_engine/tests
.\.venv\Scripts\python.exe -m pytest backend/app/tests/test_security_hardening.py
.\.venv\Scripts\python.exe -m pytest backend/app/tests/test_safety_edges.py -k negation
```

Current status: **262 passed** - **50 engine** + **212 backend**.

`pytest.ini` sets `pythonpath = . backend` and
`testpaths = backend/app/tests recommendation_engine/tests`, so both suites run
from the project root.

## Engine tests (`recommendation_engine/tests`)

| File | Tests | Focus |
|------|------:|-------|
| `test_contract.py` | 3 | Public interface / registry |
| `test_sequential.py` | 4 | Pure-Python reference backend |
| `test_numpy.py` | 6 | Vectorised backend correctness |
| `test_cpp.py` | 9 | Native backends, protocol, fallback behaviour |
| `test_hpc.py` | 8 | OpenMP/SIMD modes, determinism, thread diagnostics |
| `test_validation.py` | 18 | Shapes, NaN/inf, zero vectors, duplicates, top_k, ties |
| `test_gpu_placeholder.py` | 2 | `cuda` never claims execution |

Cross-backend tests assert identical Top-K ids and scores (within tolerance)
for the same inputs. Native backends require the built binary at
`recommendation_engine/cpp/build/recommend.exe`; rebuild with:

```powershell
.\.venv\Scripts\python.exe -m recommendation_engine.cpp.build --force
```

## Backend tests (`backend/app/tests`)

| File | Tests | Focus |
|------|------:|-------|
| `test_auth.py` | 10 | Register, login, token, me, change password |
| `test_profile.py` | 3 | Profile create/read/update, validation |
| `test_resources.py` | 6 | Catalog list/filter/types/detail |
| `test_directory_insights.py` | 7 | Demo seeding, directory filters, doctor booking, report insights |
| `test_engine_api.py` | 14 | Engine endpoints, fallback, validation, CPU/GPU compare, performance |
| `test_ingestion.py` | 4 | Sources, permissions, idempotency |
| `test_reports.py` | 10 | Upload, extraction, ownership, deletion |
| `test_assessments.py` | 10 | Safety triage endpoints |
| `test_chat.py` | 8 | Conversations, RAG replies, citations, source grouping |
| `test_trackers.py` | 4 | Tracker + entry lifecycle, stats |
| `test_appointments_history.py` | 6 | Appointments, unified timeline |
| `test_security_hardening.py` | 21 | Token/hash/email edge cases, OpenAPI, CORS, `/ui/` static serving |
| `test_resource_edges.py` | 19 | Pagination, wildcard escaping, inactive rows, engine edges |
| `test_report_edges.py` | 9 | Traversal, OCR fallback/success, failure mapping, parser |
| `test_safety_edges.py` | 40 | Every urgency rule, negation scope, escalation, specialty |
| `test_chat_edges.py` | 7 | Empty catalog, titles, provider fallback, ranking |
| `test_tracker_appointment_edges.py` | 20 | Ordering, bounds, null semantics, non-finite values, zero IDs, owner scope |
| `test_ingestion_history_edges.py` | 10 | Embeddings off, audit, malformed records, cross-source ids, history |
| `test_hospital_ingestion.py` | 4 | BeautifulSoup hospital parsing, field persistence, idempotency, permissions |

## Fixtures and test database

`backend/app/tests/conftest.py` exposes:

| Fixture | Purpose |
|---------|---------|
| `client` | `TestClient` with an isolated in-memory SQLite DB |
| `db_session` | Direct session on the same in-memory database |
| `auth_headers` | Registered + logged-in normal user |
| `other_user_headers` | A second user for ownership tests |
| `superuser_headers` | Admin token for ingestion |
| `seeded_resources` | 28 synthetic demo rows + 11 affiliations; returns created resource count |

The test app uses a SQLite `StaticPool` so every connection sees the same
in-memory schema. It sets `AUTO_CREATE_TABLES=false`, `SECRET_KEY` to a test
value, and `ENVIRONMENT=test`; tables are created directly from `Base.metadata`
inside the fixture. Upload tests redirect `UPLOAD_DIR` to `tmp_path`.

## What is covered

- Happy paths and auth failures (401), permissions (403), missing/foreign
  objects (404), and validation (422).
- Root discovery and static website serving: `/ui/` returns the Aarogya Marg
  HTML, and `app.js`, `styles.css`, and `favicon.svg` return 200.
- Token tampering: wrong signature, expiry, wrong `type`, deleted/inactive user.
- Password storage format, unsupported hashes, generic login errors, email case.
- Catalog pagination, filters, literal `%`/`_`, inactive exclusion, bounded
  limits.
- Demo directory seeding idempotency, doctor/specialty/facility filters,
  affiliation counts, doctor-aware booking auto-fill, unaffiliated-facility
  rejection, and report insights (videos, doctors, demo bookings, owner scope).
- Recommendation fallback honesty (`cpp`/`cuda` â†’ NumPy), empty catalog, dot
  metric, embedding refresh when model/dimension changes.
- Report filename traversal, size limit, OCR unavailable vs OCR success vs
  processing failure, corrupt PDFs, newest-first lists.
- Safety rules: emergency/high/moderate/low, negation within and across
  clauses ("no chest pain but difficulty breathing" must still escalate),
  severity escalation, specialty mapping, unique concerns.
- Chat: empty catalog honesty, title truncation, ranked sources, provider
  failure fallback, emergency/high banners.
- Trackers: tie ordering, pagination bounds, empty summaries, non-finite
  rejection (including raw `Infinity`/`NaN` JSON), null clear vs ignore, note
  trimming.
- Appointments: ordering, null semantics, invalid status, owner scoping.
- Ingestion: embeddings off, audit record contents, malformed records,
  per-source dedupe, idempotency.
- History: aggregation, ordering, limits, detail formatting, new-user emptiness.

## Notes and limitations

- `pytest-cov` is **not installed**, so `--cov` is unavailable. Test counts and
  behavioural coverage are reported instead of a coverage percentage.
- Tests avoid network access; OCR uses monkeypatched Tesseract behavior, and
  the LLM is always the offline mock (or a deliberately failing fake).
- A `StarletteDeprecationWarning` about `httpx` is emitted by the pinned
  TestClient; it does not affect results.
- C++/OpenMP tests are only meaningful after building the native binary. A
  missing binary is handled by the backend's fallback, but run the build first
  for full native coverage.
- Demo directory/booking tests use only synthetic `example.invalid` links; no
  network call or real booking is made.
- No test requires a running PostgreSQL or Docker daemon.

## Adding tests

1. Put backend tests in `backend/app/tests/test_<topic>.py`.
2. Reuse `client` plus `auth_headers` (or `superuser_headers`).
3. For persistence checks, use `db_session` and call `expire_all()` after an API
   write before re-reading.
4. Prefer monkeypatching `app.ocr.extractor.tesseract_available`,
   `_ocr_image_bytes`, or `app.services.report_service.extract_text` over
   external dependencies.
5. Register fake ingestion sources with
   `monkeypatch.setitem(registry._SCRAPERS, "name", factory)`.
6. Keep assertions deterministic: use fixed timestamps for tie tests and avoid
   relying on wall-clock resolution.





