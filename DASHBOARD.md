# Milestone 8 — CivicReplay web dashboard

A responsive, local frontend for the existing read-only CivicReplay API,
implemented in HTML, CSS and JavaScript. FastAPI serves the frontend and API
from the same origin, so no additional Node.js or frontend package install is
required. The dashboard never fetches municipal datasets directly and does not
modify them.

## Start on Windows

From the existing inner project directory (with Milestones 1–7 installed):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn dashboard:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/dashboard/ in Chrome or Edge. If the prior API server
is still running, stop it with Ctrl+C before starting the dashboard server.
The existing API and /docs remain available on this server.

## Features

- **Overview:** city switch, distinct observed requests, stored versions,
  capture runs, recent update events, native status distribution and
  collection activity. The last-collection time is explicitly UTC.
- **Request explorer:** search by ID, type or department; filter by native
  status; choose one of the latest 100 capture snapshots; next/previous
  pages preserve a fixed snapshot and filter combination.
- **Request history:** open any observed request, see its first recorded
  version and changed fields on later recorded versions, with capture IDs
  and timestamps. Additional history is paginated.
- **Change intelligence:** compare two capture runs from the same city,
  count changed and unchanged endpoint states, first-observed records and
  observed update events, and inspect field-level example differences.
- **Collection history:** see accepted, rejected and fetched counts from
  recent runs; load older runs. Refresh reloads saved observations; it does
  not trigger ingestion.
- **Source and coverage:** official dataset links and watermarks; missing
  databases, unavailable metrics, empty results and errors are presented
  explicitly rather than replaced with invented values.

## Manual UI verification

1. Verify the default Dallas overview contains the stored local observations.
2. Select Chicago and confirm the source and counts change.
3. In Request explorer, search for a visible request ID and open History.
4. Clear the filters, page forward/back, then choose an earlier snapshot.
5. In Change intelligence, select two runs and compare.
6. In Collection history, check that the observed timestamps and counts match
   the API; narrow the window to check the responsive layout.
7. Stop the server with Ctrl+C.

## Verification and limitations

62 Python tests passed in the development workspace, including 5 new dashboard
serving/integration tests. JavaScript syntax was checked, and a Node-based
DOM-model integration smoke test exercised the frontend against a running
local API with previously captured Dallas and Chicago records. That smoke
test verified city counts, pagination, search, history, comparison and
collection history. A rendered Chromium test could not run because the
browser binary was absent in the development environment; the manual
desktop/mobile visual check remains outstanding.

This is an independent portfolio prototype. Status labels and collection
windows vary by city; counts are **observed** requests rather than citywide
totals, and comparison cannot discover updates between observations. No
locations are collected or mapped. Snapshot choice is limited to the
most recent 100 runs in the current UI. There is no public authentication,
cloud deployment, or scheduled server-side refresh yet. Run this server
on localhost only.
