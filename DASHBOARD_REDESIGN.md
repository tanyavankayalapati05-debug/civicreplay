# CivicReplay — photographic dashboard redesign

This redesign replaces the original sidebar layout with a horizontal app
navigation, large photographic feature area, two selectable city photo
cards with real observed request counts, a high-contrast snapshot overview,
a native-status donut chart, and restyled charts, request tables and timelines.

There are four bundled city photographs (a day photo for each selector and
a dusk photo for each feature banner), downloaded from Wikimedia Commons.
They are static illustrative photographs, not live images or pictures of
specific service incidents. See `dashboard/images/ATTRIBUTION.md` for the
source pages, author credits and applicable licenses. All photos are included
in the ZIP; the UI does not need external image downloads.

The API, ingestion code and both SQLite databases are unchanged. In the
combined app, the root URL now redirects to the dashboard. The standalone
`api:app` retains its original JSON root.

## Run
Stop the running server. From the existing inner CivicReplay project folder:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn dashboard:app --host 127.0.0.1 --port 8001
```

Open http://127.0.0.1:8001/ on your development computer. If the browser shows
the old layout, press Ctrl+F5. Click Dallas and Chicago to switch the view;
request history, comparisons and filtering still use the same live local API.

## Verification
64 Python tests pass, including new photo-serving and redirect tests.
The JavaScript passed syntax checks and a Node-based DOM-model smoke test
against a running local API populated with previously captured real Dallas
and Chicago observations. All four JPEGs were verified via HTTP. A rendered
browser review is still outstanding: no Chromium executable was installed
and the browser download was blocked in the testing environment.
