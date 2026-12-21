# Replay Studio

An independent observatory of captured 311 data. Run from your existing CivicReplay repository, preserving its local databases, virtual environment, and Git history.

## Install the update (Windows PowerShell)

Stop the previous server with Ctrl+C. From your existing repository:

```powershell
cd "$HOME\Downloads\CivicReplay_Milestone_1\civicreplay"
Expand-Archive -Path "$HOME\Downloads\CivicReplay_Replay_Studio.zip" -DestinationPath . -Force
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn dashboard:app --host 127.0.0.1 --port 8001
```

Open http://127.0.0.1:8001/ in Chrome and use Ctrl+F5 if cached. Requires the previous REST API and multi-city milestones, plus installed API dependencies. If the virtual environment is not ready, use the existing `requirements-api.txt`.

## Use the studio

- Select Dallas or Chicago, choose a baseline capture, and drag the ending-capture timeline. Play moves through captured observations; the speed selector changes the viewing interval.
- The two snapshot totals and four mutually exclusive category tiles describe the selected endpoints. Click a tile to filter request-level evidence.
- Each ribbon shows the count of requests with that exact native status path. Click a ribbon, a path button, or the dropdown to inspect it. Up to 18 paths are drawn; all paths are selectable.
- Open individual record cards to inspect changed fields or the complete observed version history.
- Overview, Requests and Collection history remain available.

## Data semantics

First observed does not necessarily mean newly created in the real world. A status transition is an observed endpoint difference, not proof of the exact time or sequence of changes. A request missing from a later capture is not assumed deleted. Reverted changes can result in unchanged endpoints with nonzero update events. The two cities use independent databases and native status vocabularies; their sample sizes and capture windows can differ. Do not interpret sample differences as city service quality rankings. The browser only reads local recorded data; it does not fetch or simulate fresh city records. Collect new observations separately, then refresh the dashboard.

## API

`GET /api/v1/cities/{city}/replay?from_run=1&to_run=2` returns category counts, observed update events, and status paths.

`GET /api/v1/cities/{city}/replay/requests?from_run=1&to_run=2&kind=status_changed` returns paginated request evidence. Optional `flow`, `after`, and `limit` filter and page the exact selected endpoints.

The dashboard uses these endpoints, preserving source-native statuses, privacy-preserving canonical request fields, and independent city databases.
