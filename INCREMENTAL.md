# CivicReplay — Incremental ingestion

This milestone adds read-only, timestamp-windowed ingestion for the Dallas API.
It preserves earlier manual capture runs and historical versions in the same
SQLite database. The one updated core file adds an optional transaction callback
so a successful capture and its watermark commit together.

## Run on Windows

From the inner project directory:

```powershell
py -m unittest discover -s tests -v
py incremental.py --lookback-hours 12 --page-size 500 --max-pages 30
py incremental.py --status
py incremental.py --page-size 500 --max-pages 30
py civicreplay.py summary
py changes.py
```

On the first run, the source's newest published update timestamp defines the
upper boundary. The lookback controls how far back the initial window goes.
On later runs the stored watermark, minus the configurable overlap, defines the
lower boundary. A repeated run can legitimately report unchanged rows.
The existing collector still performs bounded recent snapshots; do not run it
concurrently with incremental ingestion.

## What is different?

- Uses ordered keyset pagination by source update time and request number.
- Freezes the upper timestamp boundary at the start of each sync.
- Rechecks the previous hour by default to reduce missed late updates.
- Keeps the existing field allowlist and does not retain addresses or coordinates.
- If any page fails, is invalid, or the page budget is exhausted, the complete
  fetched window is not committed and the previous checkpoint is unchanged.
- Saves the checkpoint and historical versions in the same SQLite transaction.
- Retries selected transient API failures, but not TLS errors or rate limits.
- The tests use scripted responses, so tests run without contacting the city API.

## Expected limits

This is a bounded incremental polling prototype, not complete change data
capture. The source exposes mutable current records, not a version stream.
Records may change during pagination; intermediate versions and late updates
older than the overlap may be missed. Missing rows are not deletions.
We assume unique request numbers and a stable ordering for the fields used
as a cursor. No coverage before the initial lookback is implied. Floating source
timestamps are preserved without assuming a timezone.
A source rollback, invalid page, or exhausted cap stops the run conservatively.
The initial lookback can be reduced if there is too much data. Once a checkpoint
exists, lookback no longer applies: increase the page budget or design a separate
bounded catch-up process. The page budget limits memory, and the entire window
is buffered before writing; large backfills will need a different design.

Run only one ingestion process against this local database at a time.
The checkpoint is a source timestamp and does not establish freshness relative
to the current time. The prototype does not notify users or run in the cloud.

## Source

- Dallas public dataset: https://www.dallasopendata.com/Services/311-Service-Requests-October-1-2000-to-Present/4n3h-rfqm
- Socrata floating timestamps: https://dev.socrata.com/docs/datatypes/timestamp.html
- Socrata text literals: https://dev.socrata.com/docs/datatypes/text
