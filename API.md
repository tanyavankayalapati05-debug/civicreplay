# Milestone 7 — CivicReplay REST API

CivicReplay now has a versioned, read-only HTTP service using FastAPI and
Uvicorn. It reads the existing SQLite databases for Dallas and Chicago, without
making live city API calls or changing the database schema. Interactive
Swagger UI is available at http://127.0.0.1:8000/docs and the generated OpenAPI
contract at http://127.0.0.1:8000/openapi.json.

## Windows setup

Open PowerShell in the existing inner project folder.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-api.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Using the virtual environment interpreter directly avoids PowerShell activation
script policy restrictions. If you already have a working .venv, reuse it.
Keep the server terminal running, then use the browser to open /docs.
Stop the server with Ctrl+C. Do not expose this server to the public internet.

## Endpoints

| GET endpoint | Purpose |
| --- | --- |
| /api/v1/health | Check that the service is running |
| /api/v1/cities | Source overview, observed counts, raw status counts and checkpoint |
| /api/v1/cities/{city}/runs | Paginated collection runs |
| /api/v1/cities/{city}/requests | Paginated request states as observed at a selected capture run |
| /api/v1/cities/{city}/requests/{request_id}/history | Paginated observed history of one request |
| /api/v1/cities/{city}/changes | Compare selected capture runs; defaults to latest two |

Use city keys dallas or chicago. Request filters include exact native status
and case-insensitive literal substring q over ID, type and department. Page
sizes are bounded. For request listings, send next_cursor as after and preserve
as_of_run and filters after the first page so new captures do not shift the
selected snapshot. For history, send next_cursor as after_version and preserve
as_of_run. For runs, send next_cursor as before. A null next_cursor means there
are no more results for that page query.

## Engineering decisions

- Each endpoint opens and closes its own SQLite read-only connection. The
  transaction gives a consistent view within that request. The data pipeline
  remains responsible for ingestion.
- City names map only to allowlisted sources and database paths.
- Database queries use bound parameters; request sizes and inputs are validated.
- API records are projected to the existing field allowlist and response models.
- HTTP 404 indicates missing city, database, capture run or request; HTTP 409
  indicates insufficient runs for comparison; HTTP 422 indicates invalid
  parameters; HTTP 503 indicates unavailable or invalid local storage.
- City status semantics and observation windows remain source-specific. Missing
  observations are never evidence of deletion. Liveness does not imply freshness.
- The local prototype has no public authentication, rate limiting, deployment
  or performance benchmarking. The overview and comparison may scan all observed
  records; the list query computes latest versions. Large production datasets
  need further indexing, aggregation, caching and operational protections.

## Verification

57 tests passed in the development workspace, including 14 new HTTP/API tests
using temporary SQLite databases. A Uvicorn smoke test also read both cities'
actual previously captured datasets, verified pagination and compared two
Chicago captures. Tests ran with Python 3.12, FastAPI 0.141.1,
Uvicorn 0.52.1, and HTTPX 0.28.1. The Python version on another machine may differ.
Dependencies use bounded version ranges rather than a fully locked environment.

Next: build the dashboard on this API with city selection, snapshots, change
history and clear provenance.
