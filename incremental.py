"""Checkpointed, bounded ingestion for the Dallas public snapshot API.

The watermark is a source timestamp, not a guarantee of complete CDC.
Run one writer at a time. A completed window and its checkpoint commit together.
"""
import argparse
from contextlib import closing
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from civicreplay import SOURCE, FIELDS, canonicalize, capture, connect
from collector import retryable


CHECKPOINT_SCHEMA = """
CREATE TABLE IF NOT EXISTS ingestion_checkpoints (
    source TEXT PRIMARY KEY,
    watermark TEXT NOT NULL,
    last_run_id INTEGER NOT NULL REFERENCES runs(run_id)
)
"""
BASE_FILTER = "service_request_number IS NOT NULL AND update_date IS NOT NULL"
ORDER = "update_date ASC, service_request_number ASC"


def timestamp(value):
    """Parse a Socrata floating timestamp without inventing a timezone."""
    if not isinstance(value, str) or "T" not in value:
        raise ValueError("Missing or invalid source timestamp")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is not None or parsed.microsecond % 1000:
        raise ValueError("Expected a floating timestamp with millisecond precision")
    return parsed


def stamp(value):
    return value.isoformat(timespec="milliseconds")


def literal(value):
    """Escape a SoQL string value, including embedded apostrophes."""
    return "'" + value.replace("'", "''") + "'"


def row_key(row):
    item = canonicalize(row)
    return timestamp(item["update_date"]), item["service_request_number"]


def query_url(params):
    return SOURCE + "?" + urlencode(params)


def get_rows(params, *, attempts=3, sleep=time.sleep):
    url = query_url(params)
    req = Request(url, headers={
        "User-Agent": "CivicReplay-Portfolio/0.2",
        "Accept": "application/json"
    })
    for attempt in range(1, attempts + 1):
        try:
            with urlopen(req, timeout=45) as response:
                rows = json.load(response)
            if not isinstance(rows, list):
                raise ValueError("Expected a JSON array")
            return rows
        except (URLError, OSError, ValueError) as error:
            if isinstance(error, HTTPError):
                error.close()
            if attempt == attempts or not retryable(error):
                raise
            sleep(2 ** (attempt - 1))


def upper_params():
    return {
        "$select": "update_date,service_request_number",
        "$where": BASE_FILTER,
        "$order": "update_date DESC, service_request_number DESC",
        "$limit": "1"
    }


def page_params(lower, upper, after, limit):
    where = (
        BASE_FILTER
        + " AND update_date >= " + literal(stamp(lower))
        + " AND update_date <= " + literal(stamp(upper))
    )
    if after is not None:
        date, request_id = after
        value = literal(stamp(date))
        where += (
            " AND (update_date > " + value
            + " OR (update_date = " + value
            + " AND service_request_number > " + literal(request_id) + "))"
        )
    return {
        "$select": ",".join(FIELDS),
        "$where": where,
        "$order": ORDER,
        "$limit": str(limit)
    }


def read_checkpoint(db):
    db.execute(CHECKPOINT_SCHEMA)
    row = db.execute(
        "SELECT watermark, last_run_id FROM ingestion_checkpoints WHERE source=?",
        (SOURCE,)
    ).fetchone()
    if row is None:
        return None
    return {"watermark": row[0], "last_run_id": row[1]}


def fetch_window(query, lower, upper, page_size, max_pages):
    rows = []
    seen = set()
    after = None
    pages = 0
    while pages < max_pages:
        page = query(page_params(lower, upper, after, page_size))
        if not isinstance(page, list) or len(page) > page_size:
            raise ValueError("Invalid page response")
        if not page:
            return rows, pages
        pages += 1
        for row in page:
            key = row_key(row)
            if not lower <= key[0] <= upper:
                raise ValueError("Row timestamp outside requested window")
            if after is not None and key <= after:
                raise ValueError("Page did not advance in strict key order")
            if key[1] in seen:
                raise ValueError("Duplicate request ID in window; checkpoint not advanced")
            seen.add(key[1])
            rows.append(row)
            after = key
        if len(page) < page_size:
            return rows, pages

    # A full final page does not prove there is no following page.
    probe = query(page_params(lower, upper, after, 1))
    if not isinstance(probe, list):
        raise ValueError("Invalid final-page probe")
    if probe:
        raise ValueError(
            "Page budget exhausted; checkpoint unchanged. "
            "Increase --max-pages or use a smaller initial --lookback-hours."
        )
    return rows, pages


def sync(db, *, page_size=500, max_pages=30, lookback_hours=12,
         overlap_minutes=60, query=get_rows):
    if not 1 <= page_size <= 1000 or not 1 <= max_pages <= 100:
        raise ValueError("page-size 1–1000; max-pages 1–100")
    if not 1 <= lookback_hours <= 168 or not 1 <= overlap_minutes <= 1440:
        raise ValueError("lookback-hours 1–168; overlap-minutes 1–1440")
    previous = read_checkpoint(db)
    latest = query(upper_params())
    if not isinstance(latest, list) or len(latest) != 1:
        raise ValueError("Source latest timestamp unavailable; checkpoint unchanged")
    upper = row_key(latest[0])[0]
    if previous is None:
        lower = upper - timedelta(hours=lookback_hours)
    else:
        old = timestamp(previous["watermark"])
        if upper < old:
            raise ValueError("Source watermark moved backwards; investigate before resuming")
        lower = old - timedelta(minutes=overlap_minutes)

    rows, pages = fetch_window(query, lower, upper, page_size, max_pages)
    if not rows:
        raise ValueError("Source window unexpectedly empty; checkpoint unchanged")

    def save_checkpoint(connection, run_id, counts):
        # This executes inside capture's transaction, after the versions.
        current = connection.execute(
            "SELECT watermark, last_run_id FROM ingestion_checkpoints WHERE source=?",
            (SOURCE,)
        ).fetchone()
        expected = None if previous is None else (
            previous["watermark"], previous["last_run_id"]
        )
        if current != expected:
            raise ValueError("Checkpoint changed concurrently; retry with one writer")
        if counts["rejected"]:
            raise ValueError("Rejected records; checkpoint unchanged")
        connection.execute("""
            INSERT INTO ingestion_checkpoints(source,watermark,last_run_id)
            VALUES(?,?,?)
            ON CONFLICT(source) DO UPDATE SET
                watermark=excluded.watermark,
                last_run_id=excluded.last_run_id
        """, (SOURCE, stamp(upper), run_id))

    # Preserve the source query's scope in the run metadata. All pages use
    # this window and ordering; subsequent page URLs add their cursor.
    report = capture(db, rows, query_url(
        page_params(lower, upper, None, page_size)), before_commit=save_checkpoint)
    return {
        "mode": "incremental_window",
        "previous_checkpoint": previous["watermark"] if previous else None,
        "window_start": stamp(lower),
        "window_end": stamp(upper),
        "pages": pages,
        "page_size": page_size,
        "checkpoint": stamp(upper),
        **report
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/civicreplay.sqlite")
    parser.add_argument("--page-size", type=int, default=500)
    parser.add_argument("--max-pages", type=int, default=30)
    parser.add_argument("--lookback-hours", type=int, default=12)
    parser.add_argument("--overlap-minutes", type=int, default=60)
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args()
    path = Path(args.db)
    if args.status and not path.is_file():
        parser.error("Database not found.")
    started = time.perf_counter()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(connect(path)) as db:
            if args.status:
                report = {"checkpoint": read_checkpoint(db)}
            else:
                report = sync(
                    db, page_size=args.page_size, max_pages=args.max_pages,
                    lookback_hours=args.lookback_hours,
                    overlap_minutes=args.overlap_minutes
                )
        report["elapsed_seconds"] = round(time.perf_counter() - started, 3)
        print(json.dumps(report, indent=2))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Incremental sync failed: {error}\n")


if __name__ == "__main__":
    main()
