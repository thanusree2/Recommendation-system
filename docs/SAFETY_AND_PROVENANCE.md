# Safety and Provenance

This project ranks healthcare information and screens symptoms. It is **not** a
diagnostic device and must not be presented as one. The design favours
transparent rule-based behaviour, honest labels, and safe failure over
impressive-sounding output.

## Non-negotiable rules

1. Similarity is **relevance**, never risk, diagnosis, or medical advice.
2. Emergency red flags take precedence over every lower urgency signal.
3. Negated phrases ("no chest pain") do not trigger warnings, but negation must
   not hide a separate clause ("no chest pain **but** difficulty breathing").
4. Severity input may escalate urgency, never reduce it.
5. Never invent doctors, hospitals, ratings, contact details, prices, or
   availability.
6. Never claim GPU/native execution that did not happen; fall back honestly.
7. Every AI/report/recommendation surface carries a disclaimer.
8. Scraped data defaults to `unverified`; demo data is `synthetic_demo`; only
   explicitly reviewed data may be `verified`.

## Symptom screening

Implemented in `backend/app/services/safety_service.py`. Matching is
deterministic and explainable.

### Urgency levels

| Urgency | Meaning | Example inputs | Next step |
|---------|---------|----------------|-----------|
| `emergency` | Possible time-critical emergency | chest pain, difficulty breathing, face drooping, seizure, severe bleeding, suicidal thoughts, anaphylaxis, sudden severe headache | Call local emergency services / go to an emergency department now |
| `high` | Needs professional care today | high fever, severe abdominal pain, persistent vomiting, new confusion, pregnancy bleeding, sudden vision loss | Contact a clinician or urgent care today |
| `moderate` | Book a clinician | fever, vomiting/diarrhoea, abdominal pain, rash, dizziness, urinary pain, ear pain | Book an appointment; monitor; escalate if worse |
| `low` | Self-care + monitor | runny/stuffy nose, sore throat, cough, mild headache, fatigue | Rest, hydrate, consult if persistent/worsening |

Every level returns `next_steps` and a `disclaimer`. Only `emergency` includes
an `emergency_warning`.

### Rule categories

- **Emergency:** chest pain/pressure/tightness, breathing difficulty, stroke
  signs (face droop, arm weakness, slurred speech, sudden numbness), loss of
  consciousness/seizure, severe bleeding/coughing or vomiting blood, self-harm
  or suicide, anaphylaxis/throat or tongue swelling, thunderclap headache.
- **High:** high fever (≥103 °F phrases), severe abdominal pain, persistent
  vomiting/dehydration, new confusion, bleeding in pregnancy, sudden vision
  loss.
- **Moderate:** fever, vomiting/diarrhoea, abdominal pain, rash/hives,
  dizziness, urinary pain, ear pain.
- **Low:** cold-like symptoms, cough, headache, fatigue.

### Negation and clause scope

- Matching is case-insensitive with word boundaries and flexible whitespace.
- A negation word (`no`, `not`, `without`, `denies`, `denied`, `never`) within
  60 characters before a phrase suppresses that phrase.
- The negation window is truncated at the last clause boundary: `. ; ! ? ,`
  or `but`, `however`, `although`, `though`, `yet`.
- `and`/`or` are deliberately **not** boundaries, so
  "no chest pain or shortness of breath" negates both. The trade-off is
  documented: clause splitting is a heuristic, not full NLP.
- Example: "no chest pain but difficulty breathing" → `emergency`.
  "denies chest pain, reports difficulty breathing" → `emergency`.

### Escalation and output

- Overall urgency is the maximum matched rule urgency.
- `severity` values `severe`, `very severe`, or `extreme` escalate `low→moderate`
  and `moderate→high`. It never lowers `high`/`emergency`.
- `concerns` are unique rule labels ordered by urgency, capped at 8.
- `recommended_specialty` comes from the highest-urgency matched rule that has
  one, otherwise `General Medicine`.
- Unmatched text stays `low` with no invented concerns.

### Limitations

- English phrase lists, not a validated clinical triage instrument.
- Cannot detect paraphrases, misspellings, or subtle presentations outside the
  rules.
- Not a substitute for emergency services; users should not wait for a result.

## AI assistant / RAG

- The assistant retrieves catalog resources through the same recommendation
  path, then asks the configured provider for an answer grounded in those
  resources.
- Default provider is an offline mock; no key or network is required.
- If a configured provider fails, the response uses the mock fallback and
  reports `provider="mock_fallback"` instead of pretending success.
- With no matching resources, it says it could not find matching resources; it
  does not fabricate sources.
- `emergency_warning` is prepended for emergency urgency; high urgency adds
  prompt-care guidance; every reply includes the disclaimer.
- Sources carry `resource_id`, title, source name, provenance, score, and a
  short "why". Citation does not imply endorsement or verification.

## Reports and OCR

- Extracted parameters are **suggestions**, always `needs_review=true`.
- Confidence is `0.8` for text-PDF extraction and `0.6` for OCR.
- Missing Tesseract yields status `ocr_unavailable` (with an explanation), not a
  fake success. Unexpected crashes yield `failed`. Successful extraction is
  `processed`.
- Every report response includes a safety note telling users to confirm values
  with a clinician.
- Uploads are validated by size, MIME type, and magic bytes; filenames are
  sanitised and files stored under UUID names.

## Recommendations

- Scores measure text/embedding similarity only.
- Response includes `safety_note`; the `why` field explains shared terms rather
  than implying clinical suitability.
- Inactive resources are excluded.
- Backend fallback is explicit (`backend`, `requested_backend`,
  `fallback_used`); `cuda` never claims execution.
- Demo catalog entries are synthetic and labelled as such.

## Provenance

`healthcare_resources.provenance_status` is one of:

| Value | Meaning | How it is set |
|-------|---------|---------------|
| `verified` | Reviewed against the named source | Only by an explicit review process (not automated today) |
| `synthetic_demo` | Locally generated demo content | Seed script; names contain "Demo", generic educational text |
| `unverified` | Scraped/imported but not reviewed | Default for `ScrapedResource` and therefore for new ingestion |

### Guarantees

- The synthetic dataset source is named
  `"Synthetic demo dataset (not medical advice)"` and every row is
  `synthetic_demo`. The `demo_hospitals` BeautifulSoup fixture is also entirely
  synthetic and labelled `synthetic_demo`.
- Demo hospitals/clinics/doctors are clearly named "Demo ..." and contain no
  real ratings, real addresses, or real contact details. Any phone or address
  shown is an obvious placeholder (for example `+91-00000-00001`).
- Ingestion never promotes provenance automatically. A real scraper must set
  license/attribution and should remain `unverified` until reviewed.
- `resource_sources` records type, base URL, license, attribution, and notes.
- Ingestion runs write an `ingestion.run` audit log with seen/created/skipped/
  error counts.
- Deduplication is per source + `external_id`, avoiding false collisions between
  unrelated sources.

## Demo directory and booking

- Doctors, facilities, departments, schedules, and booking links are synthetic
  demo rows (`synthetic_demo`), generated locally. Names contain "Demo".
- Booking URLs use `https://example.invalid/...`, which cannot resolve to a real
  provider. They exist only to demonstrate the UI/API flow.
- `POST /appointments` with `doctor_id` creates a local record and copies the
  demo link. It does not check availability, reserve a slot, contact a provider,
  or confirm an appointment.
- `POST /reports/{id}/insights` maps lab-value keywords to specialties for
  navigation. This is a demo heuristic, not a diagnosis or clinical coding.
- Report insights always include a safety note and a disclaimer that the
  directory and booking data are placeholders.
- Real provider data must be supplied by a licensed source with attribution and
  must remain `unverified` until reviewed.

## Audit and privacy-sensitive actions

`audit_logs` records action, optional user, entity/id, JSON detail, IP field, and
timestamp. Ingestion is audited today. Authentication and other
privacy-sensitive actions can be added through `record_audit` without changing
call sites.

## What the system will not do

- Diagnose a condition or rule out serious illness.
- Tell a user they do not need care.
- Claim a GPU/native run that failed.
- Invent providers, ratings, contacts, or availability.
- Present synthetic/unverified data as verified.
- Hide an emergency behind a mild-sounding match or a negation in a different
  clause.

## User-facing disclaimer

> This screening is informational and not a diagnosis. It cannot rule out
> serious illness. When in doubt, seek professional medical care.

For emergencies, the warning is stronger: call the local emergency number or go
to the nearest emergency department now, and do not wait for an online result.
