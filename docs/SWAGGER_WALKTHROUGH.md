# Swagger Walkthrough: Upload -> Insights -> Demo Booking

This walkthrough verifies the full demo flow in Swagger UI. Everything uses the
synthetic demo directory; no real doctor, hospital, availability, or booking is
involved.

## 1. Start the API

From the project root:

```powershell
.\run-api.ps1
```

This sets `PYTHONPATH` to `backend/` and the project root, then starts Uvicorn on
`http://127.0.0.1:8000`. Use `.\run-api.ps1 -Port 8010` to change the port.

Open <http://127.0.0.1:8000/docs>. Swagger now lists tags in workflow order:
`root`, `health`, `auth`, `profile`, `documents`, `resources`, `directory`,
`recommendations`, `assessments`, `chat`, `trackers`, `appointments`,
`history`, `engine`, `ingestion`.

The OpenAPI schema is also at <http://127.0.0.1:8000/openapi.json>.

## 2. Ensure demo data exists

The current local `data/dev.db` is already migrated and seeded with **28
resources + 11 affiliations**. To confirm, call `GET
/api/v1/directory/doctors` in Swagger: it should return `count: 10`.

For a fresh database:

```powershell
# From backend/
..\.venv\Scripts\python.exe -m alembic upgrade head
```

Then choose one option:

**Option A - one-off seed (no superuser needed):**

```powershell
..\.venv\Scripts\python.exe -c "from app.database.session import SessionLocal; from app.scrapers.seed_data import seed_demo_data; db=SessionLocal(); print(seed_demo_data(db)); db.close()"
```

Expected output:

```text
{'created_resources': 28, 'created_affiliations': 11, 'total_resources': 28, 'total_affiliations': 11}
```

**Option B - seed on development startup:**

Add this to `backend/.env` and restart the server:

```text
SEED_DEMO_ON_STARTUP=true
```

**Option C - superuser endpoint:**

Register a user first (step 3), promote that account, then call
`POST /api/v1/ingestion/seed-demo` in Swagger. From `backend/`:

```powershell
..\.venv\Scripts\python.exe -c "from sqlalchemy import select; from app.database.session import SessionLocal; from app.models.user import User; db=SessionLocal(); u=db.execute(select(User).where(User.email=='YOUR_EMAIL')).scalar_one(); u.is_superuser=True; db.commit(); print(u.email, u.is_superuser); db.close()"
```

Log out/in afterwards so `/auth/me` reflects the change, then authorize again.
Seeding is idempotent: running it twice creates `0` new rows.

## 3. Register and authorize

1. Expand `POST /api/v1/auth/register` -> **Try it out**.
2. Send:

```json
{
  "email": "patient@example.com",
  "password": "StrongPass123",
  "full_name": "Demo Patient"
}
```

3. Click **Authorize** (top right).
4. Username = `patient@example.com`; password = `StrongPass123`.
5. Swagger calls `POST /api/v1/auth/token`, stores the bearer token, and locks
   the icon.

If you prefer manual login, `POST /api/v1/auth/login` also returns
`access_token`; use `Bearer <token>` in the Authorization header.

## 4. Browse the demo directory

Call these unauthenticated endpoints:

| Request | Expected |
|---------|----------|
| `GET /api/v1/directory/doctors` | `count: 10` |
| `GET /api/v1/directory/doctors?condition=diabetes` | Includes `Dr. Demo Kapoor`, specialty `Endocrinology` |
| `GET /api/v1/directory/doctors?specialty=Dermatology` | One dermatology demo doctor |
| `GET /api/v1/directory/specialties` | 10 specialties with doctor counts |
| `GET /api/v1/directory/facilities` | 2 facilities, affiliation counts sum to 11 |
| `GET /api/v1/directory/doctors/{doctor_id}` | Doctor plus affiliations/schedules |

Every doctor has `provenance_status` in the catalog as `synthetic_demo` and a
`booking_url` starting with `https://example.invalid/`.

## 5. Create a text-PDF lab report

Image OCR needs Tesseract. For this walkthrough use a text PDF, which works
offline with PyMuPDF.

From `backend/`:

```powershell
..\.venv\Scripts\python.exe -c "import fitz; doc=fitz.open(); page=doc.new_page(); lines=['HbA1c: 6.4 %','Fasting glucose: 110 mg/dL','Total cholesterol: 180 mg/dL','LDL cholesterol: 100 mg/dL','Blood pressure: 120/80 mmHg']; [page.insert_text((72, 72 + 16*i), line) for i, line in enumerate(lines)]; doc.save('demo_lab_report.pdf'); doc.close()"
```

This creates `backend/demo_lab_report.pdf`.

1. Expand `POST /api/v1/reports` -> **Try it out**.
2. Choose `demo_lab_report.pdf` for `file`.
3. Execute.
4. Expect HTTP 201 with `status: "processed"`, `ocr_used: false`, and extracted
   parameters such as `HbA1c`, `Fasting glucose`, and `Blood pressure`.
5. Copy the response `id`.

If you upload a phone photo/scanned PDF and see `ocr_unavailable`, install
Tesseract and set `TESSERACT_CMD` in `backend/.env`, or use the text PDF above.

## 6. Generate report insights

1. Expand `POST /api/v1/reports/{report_id}/insights`.
2. Set `report_id` to the id from step 5.
3. Set `top_k` to `10` or `20`.
4. Execute.

Expected response highlights:

```json
{
  "report_id": 1,
  "status": "processed",
  "query_used": "HbA1c 6.4 % Fasting glucose 110 mg/dL ...",
  "related_specialties": ["Endocrinology", "Cardiology", "Hematology"],
  "suggestions": [
    {"resource_id": 24, "title": "Demo Video: Understanding Blood Sugar",
     "resource_type": "video", "score": 0.41,
     "provenance_status": "synthetic_demo", "booking_url": null}
  ],
  "videos": [
    {"title": "Demo Video: Understanding Blood Sugar", "resource_type": "video"}
  ],
  "doctors": [
    {"id": 17, "name": "Dr. Demo Kapoor", "specialty": "Endocrinology"}
  ],
  "bookings": [
    {"doctor_id": 17, "doctor_name": "Dr. Demo Kapoor",
     "specialty": "Endocrinology", "facility_name": "Demo General Hospital",
     "booking_url": "https://example.invalid/demo/booking/demo-doctor-endocrinology",
     "accepting_new_patients": true}
  ],
  "safety_note": "... not a diagnosis or treatment plan ...",
  "disclaimer": "... synthetic placeholders ... No real doctor is contacted ..."
}
```

Scores are relevance only. The mock/hashing embedder is offline and
deterministic, so top-K may vary slightly if query text or seed data changes.

## 7. Create a directory-linked appointment record

Use a doctor id from step 4 or from `insights.doctors`.

1. Expand `POST /api/v1/appointments` -> **Try it out**.
2. Send:

```json
{
  "doctor_id": 17,
  "scheduled_at": "2026-12-10T10:00:00",
  "notes": "Demo only; no real booking"
}
```

3. Execute. Expect HTTP 201 and auto-filled fields:

```json
{
  "id": 1,
  "provider_name": "Dr. Demo Kapoor",
  "doctor_id": 17,
  "facility_id": 1,
  "facility_name": "Demo General Hospital",
  "specialty": "Endocrinology",
  "status": "planned",
  "external_url": "https://example.invalid/demo/booking/demo-doctor-endocrinology",
  "booking_source": "directory_demo_link",
  "notes": "Demo only; no real booking"
}
```

This creates a local record only. `example.invalid` intentionally does not
resolve, and no availability check or confirmation happens.

4. Call `GET /api/v1/appointments` to see the record.
5. Call `GET /api/v1/history` to see it in the unified timeline.

## 8. Verify failure behaviour

| Scenario | Expected |
|----------|----------|
| `POST /appointments` with a doctor and a non-affiliated `facility_id` | 422 `validation_error` |
| `GET /reports/{id}/insights` as another user | 404 (owner-scoped) |
| `POST /ingestion/seed-demo` as a normal user | 403 |
| Re-run `POST /ingestion/seed-demo` as superuser | 200 with `created_resources: 0` |
| Upload `.txt` or corrupt image | 422 |
| Unknown doctor id | 404 |

## 9. What this proves / does not prove

Proved:

- Report upload and lab-value extraction work.
- Report text drives ranked educational suggestions and videos.
- Specialty hints connect report values to demo doctors/facilities.
- Appointments can be created from directory data with honest source labels.
- Owner scoping, superuser permissions, and synthetic provenance are enforced.

Not proved:

- Real provider data, ratings, credentials, live availability, or confirmation.
- Clinical validity of specialty mapping or safety triage.
- Real OCR unless Tesseract is installed.
- Real appointment booking (the URL is a placeholder).

Real hospital/doctor/booking integration remains deferred until the requirements
are confirmed with the project mentor.
