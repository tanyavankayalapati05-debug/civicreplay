# Milestone 6 — Multi-city ingestion

CivicReplay supports Dallas and Chicago through one incremental ingestion
engine. It remains an independent portfolio prototype, not an official 311
service or citywide completeness guarantee.

## Windows quick start

From the existing inner project directory:

```powershell
py -m unittest discover -s tests -v
py incremental.py --source chicago --lookback-hours 1 --page-size 1000 --max-pages 30
py incremental.py --source chicago --status
py incremental.py --source chicago --page-size 1000 --max-pages 30
py source_report.py
```

The Dallas default command is unchanged. To refresh Dallas separately:
`py incremental.py --source dallas --page-size 500 --max-pages 30`.
If the page budget is exceeded, increase it up to 100; no partial window
will be committed. The one-hour initial window limits the first Chicago
capture. Later windows resume from that city's checkpoint.

## Design

- Source adapters specify the official API endpoint, native field names,
  and city-specific local database path.
- Both cities share keyset pagination, retry behavior, input validation,
  normalized payloads, historical versions, and atomic checkpoint updates.
- Dallas retains its existing `data/civicreplay.sqlite` database.
  Chicago uses `data/chicago.sqlite`. Request identifiers are isolated by city.
  The write transaction rejects mixed-source data, including accidental
  legacy Dallas captures into a populated Chicago database.
- The read-only `source_report.py` gives separate counts, native status
  breakdowns and checkpoints in one JSON response, without creating missing
  databases. A broken city database does not hide the other city.

| Canonical field | Dallas native field | Chicago native field |
| --- | --- | --- |
| service_request_number | service_request_number | sr_number |
| service_request_type | service_request_type | sr_type |
| department | department | owner_department |
| status | status | status |
| created_date | created_date | created_date |
| update_date | update_date | last_modified_date |
| closed_date | closed_date | closed_date |
| overall_service_request_due | overall_service_request_due | unavailable |

Native statuses are retained. Chicago's due date is explicitly null; the
Dallas overdue metric must not be interpreted for Chicago. Department
definitions, status semantics, publication delays and observation windows
can differ; the overview does not rank cities or calculate comparative
performance. Source timestamps are preserved as published without assuming
timezone. Only allowlisted fields are requested; addresses and coordinates
are never requested by these adapters. The observer cannot reconstruct changes
before it started collecting or every intermediate update.

Existing `analytics.py` is Dallas-specific for now. Use `source_report.py` for
the multi-city overview. `changes.py` and `civicreplay.py history` can read the
Chicago database using their existing `--db data/chicago.sqlite` option.

## Sources

- City of Dallas: https://www.dallasopendata.com/resource/4n3h-rfqm.json
- City of Chicago: https://data.cityofchicago.org/Service-Requests/311-Service-Requests/v6vf-nfxy
- Chicago dataset metadata: https://data.cityofchicago.org/api/views/v6vf-nfxy.json

## Next

Build a read-only web API with city selection and request-level observed
history, then a dashboard with clear source coverage and timestamps.
