# CivicReplay — Reliable capture milestone

This adds a finite scheduled collector to the existing Dallas snapshot sampler.
It reuses `fetch_recent` and `capture` from `civicreplay.py`, so earlier captured
history and duplicate protection remain intact. It does not replace old files.

## Windows PowerShell

From the inner civicreplay directory:

```powershell
py -m unittest discover -s tests -v
py collector.py --cycles 2 --interval-seconds 15 --limit 1000
Get-Content data\collector_runs.jsonl -Tail 2
py civicreplay.py summary
py changes.py
```

The short interval is a two-cycle demonstration only. For ongoing collection,
set a schedule appropriate to the source's publication frequency. For example,
`py collector.py --cycles 12 --interval-seconds 3600 --limit 1000` runs 12
captures with one-hour delays, while the terminal remains open. Press Ctrl+C
to stop. The collector stops if a cycle ultimately fails; investigate the log
and resume manually. No always-on background service is installed.

## Reliability features

- Retries selected transient connection and server errors with exponential backoff.
- Does not immediately retry rate limits, invalid responses or certificate errors.
- Fetches before writing; uses the existing atomic capture transaction.
- Does not classify storage errors as transient API failures.
- Logs individual cycle results and timings under the ignored `data/` directory.
- Tests inject failures offline without making requests to the live city API.

## Limits

Each successful run still collects the newest bounded batch, not all changes.
This is not a complete incremental pipeline, real-time CDC, or multi-city engine.
The terminal must remain running; a separate scheduler or cloud worker is future
work. The JSONL operational log is appended after capture, so an interruption
between database commit and logging can leave a capture without a log entry.
Do not run concurrent collectors against the same database. No raw rows are
written to the log. The existing database still excludes addresses/coordinates.

Next: checkpointed, paginated incremental ingestion and a reusable source interface.
