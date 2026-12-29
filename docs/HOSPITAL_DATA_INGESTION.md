# Hospital Data Extraction with BeautifulSoup

## Short answer

**No real hospital data has been scraped or added.** The project now extracts
hospital records with BeautifulSoup, but the source is a bundled **synthetic
HTML fixture**. It is safe for development, tests, demos, and deployment
practice, but it is not real-world directory data.

Real hospital data requires one of:

- a licensed directory/data provider;
- an official hospital or government API;
- explicit permission to crawl a site, with robots/terms compliance.

Scraping arbitrary hospital websites is not enough to make this production
ready. It can violate terms, produce stale data, and present unverified
healthcare information as fact.

## What was added

| Item | Purpose |
|---|---|
| `backend/app/scrapers/hospital_directory.py` | Configurable BeautifulSoup hospital parser |
| `backend/app/scrapers/fixtures/demo_hospitals.html` | 3 synthetic hospital cards |
| `demo_hospitals` registry source | Offline end-to-end extraction demo |
| `backend/app/tests/test_hospital_ingestion.py` | Parser + ingestion tests |
| Extended `ScrapedResource` | Address, contact, booking URL, accepting flag |

The parser extracts:

- external id
- name/title
- summary and body
- specialty
- address, city, state, country
- contact
- website
- booking URL
- accepting-new-patients flag
- tags
- provenance status

## Try the demo extraction

### 1. Inspect the BeautifulSoup output

From `backend/`:

```powershell
..\.venv\Scripts\python.exe -c "from app.scrapers.hospital_directory import DemoHospitalScraper; [print(r.external_id, '|', r.title, '|', r.city, '|', r.contact) for r in DemoHospitalScraper().fetch()]"
```

Expected:

```text
demo-hospital-riverside | Demo Riverside Hospital | Pune | +91-00000-00001
demo-hospital-sunrise | Demo Sunrise Hospital | Pune | +91-00000-00002
demo-hospital-green-valley | Demo Green Valley Hospital | Pune | +91-00000-00003
```

### 2. List sources

```http
GET /api/v1/ingestion/sources
```

### 3. Run ingestion as a superuser

```http
POST /api/v1/ingestion/run
Authorization: Bearer <superuser-token>

{"source": "demo_hospitals", "embed": true}
```

First run creates 3 records. A second run skips 3 records because deduplication
is per source + `external_id`.

### 4. Read the directory

```http
GET /api/v1/resources?resource_type=hospital
```

## How BeautifulSoup does the extraction

The parser reads a local file or HTTP page, then uses CSS selectors:

```python
soup = BeautifulSoup(self._read(), "html.parser")

for node in soup.select("article.hospital-card"):
    title = node.select_one(".hospital-name").get_text(" ", strip=True)
    address = node.select_one(".hospital-address").get_text(" ", strip=True)
    href = node.select_one(".hospital-booking")["href"]
    booking_url = urljoin(base_url, href)
```

Each card becomes a `ScrapedResource`; the ingestion service then validates,
embeds, deduplicates, and stores it.

## Step-by-step: connect a permitted real source

### 1. Confirm permission

Check the site's terms, `robots.txt`, licensing, and whether an official API
exists. Prefer an API or licensed dataset over scraping.

### 2. Save a sample page

Use a saved HTML file first so selector work is offline and repeatable:

```text
backend/app/scrapers/fixtures/my_allowed_hospitals.html
```

### 3. Find selectors

In a browser, inspect one hospital card and identify stable selectors:

- card container, e.g. `div.facility-card`
- name, e.g. `h3.facility-name`
- address, city, state, country
- phone/contact
- website and booking links
- accepting-new-patients text

Prefer semantic class names or data attributes, not generated CSS classes
such as `css-1x2y3z`.

### 4. Configure the parser

`HospitalDirectoryScraper` accepts selector overrides:

```python
from app.scrapers.hospital_directory import HospitalDirectoryScraper

scraper = HospitalDirectoryScraper(
    name="Allowed Hospital Directory",
    location="https://example.org/hospitals",
    base_url="https://example.org",
    item_selector="div.facility-card",
    title_selector="h3.facility-name",
    summary_selector="p.facility-summary",
    address_selector="span.facility-address",
    city_selector="span.facility-city",
    state_selector="span.facility-state",
    country_selector="span.facility-country",
    contact_selector="span.facility-phone",
    specialty_selector="span.facility-specialty",
    website_selector="a.facility-website",
    booking_selector="a.facility-booking",
    accepting_selector="span.facility-accepting",
    external_id_attr="data-facility-id",
    resource_type_attr="data-facility-type",
    tags_attr="data-tags",
    default_country="India",
    license="Source license or written permission",
    attribution="Source organization",
    provenance_status="unverified",
    notes="Only use after checking robots.txt and terms.",
)
```

### 5. Register it

Edit `backend/app/scrapers/registry.py`:

```python
from app.scrapers.hospital_directory import (
    DemoHospitalScraper,
    HospitalDirectoryScraper,
)

def allowed_hospitals():
    return HospitalDirectoryScraper(
        name="Allowed Hospital Directory",
        location="https://example.org/hospitals",
        base_url="https://example.org",
        item_selector="div.facility-card",
        # ...selectors as above...
        license="Source license or written permission",
        attribution="Source organization",
    )

_SCRAPERS = {
    "demo_html": DemoHtmlScraper,
    "demo_hospitals": DemoHospitalScraper,
    "allowed_hospitals": allowed_hospitals,
}
```

### 6. Ingest and verify

Restart the API and run:

```http
POST /api/v1/ingestion/run
Authorization: Bearer <superuser-token>

{"source": "allowed_hospitals", "embed": true}
```

Then check:

```http
GET /api/v1/resources?resource_type=hospital
GET /api/v1/resources?city=Pune
```

Records remain `provenance_status="unverified"` until a review process marks
them verified.

## Production limitations

- BeautifulSoup does not execute JavaScript. If the directory is rendered by
  React/Vue, the initial HTML may be empty; use an official API, server-side
  rendered pages, or a headless browser (with permission).
- Pagination, rate limits, retries, caching, and incremental refresh need to be
  added for a real source.
- Do not scrape at request time. Ingest on a schedule into the database.
- Scraped booking links are deep links only; they do not confirm appointments
  or live availability.
- Real-world deployment still needs legal review, data-quality review, and a
  licensed/authorized source.
