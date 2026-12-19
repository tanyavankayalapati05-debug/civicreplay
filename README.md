
import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import time

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


SOURCE = "https://www.dallasopendata.com/resource/4n3h-rfqm.json"

FIELDS = (
    "service_request_number",
    "department",
    "service_request_type",
    "status",
    "created_date",
    "update_date",
    "closed_date",
    "overall_service_request_due",
)


SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id INTEGER PRIMARY KEY,
    captured_at TEXT NOT NULL,
    source_url TEXT NOT NULL,
    fetched INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    rejected INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS versions (
    version_id INTEGER PRIMARY KEY,
    request_id TEXT NOT NULL,
    run_id INTEGER NOT NULL REFERENCES runs(run_id),
    payload TEXT NOT NULL,
    digest TEXT NOT NULL,
    change_type TEXT NOT NULL
        CHECK(change_type IN ('first_seen', 'updated'))
);

CREATE INDEX IF NOT EXISTS version_request_idx
ON versions(request_id, version_id DESC);
"""


def canonicalize(row):
    if not isinstance(row, dict):
        raise ValueError("Record must be an object")

    request_id = row.get("service_request_number")

    if not isinstance(request_id, str) or not request_id.strip():
        raise ValueError("Missing service request number")

    for field in FIELDS:
        value = row.get(field)

        if value is not None and not isinstance(value, str):
            raise ValueError("Unexpected field type")

    return {
        field: row.get(field)
        for field in FIELDS
    }


def fetch_recent(limit):
    if not 1 <= limit <= 10000:
        raise ValueError("Limit must be between 1 and 10,000")

    params = {
        "$select": ",".join(FIELDS),
        "$where": (
            "service_request_number IS NOT NULL "
            "AND update_date IS NOT NULL"
        ),
        "$order": "update_date DESC, service_request_number ASC",
        "$limit": str(limit),
    }

    url = SOURCE + "?" + urlencode(params)

    if os.name == "nt":
        print("Connecting through Windows HTTPS client...")

        result = subprocess.run(
            [
                "curl.exe",
                "--fail",
                "--silent",
                "--show-error",
                "--max-time",
                "45",
                "--header",
                "Accept: application/json",
                "--user-agent",
                "CivicReplay-Portfolio/0.1",
                url,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
            timeout=50,
        )

        rows = json.loads(result.stdout)

    else:
        request = Request(
            url,
            headers={
                "User-Agent": "CivicReplay-Portfolio/0.1",
                "Accept": "application/json",
            },
        )

        with urlopen(request, timeout=45) as response:
            rows = json.load(response)

    if not isinstance(rows, list):
        raise ValueError("Unexpected API response")

    return rows, url


def connect(path):
    db = sqlite3.connect(path)

    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)

    return db


def capture(db, records, source_url, captured_at=None):

    captured_at = (
        captured_at
        or datetime.now(timezone.utc).isoformat()
    )

    clean = {}
    rejected = 0

    for row in records:
        try:
            item = canonicalize(row)
            request_id = item["service_request_number"]

            if request_id in clean:
                rejected += 1
                continue

            clean[request_id] = item

        except ValueError:
            rejected += 1

    counts = {
        "fetched": len(records),
        "accepted": len(clean),
        "rejected": rejected,
        "first_seen": 0,
        "updated": 0,
        "unchanged": 0,
    }

    with db:
        cursor = db.execute(
            """
            INSERT INTO runs
            (captured_at, source_url, fetched, accepted, rejected)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                captured_at,
                source_url,
                len(records),
                len(clean),
                rejected,
            ),
        )

        run_id = cursor.lastrowid

        for request_id, item in clean.items():

            payload = json.dumps(
                item,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            )

            digest = hashlib.sha256(
                payload.encode()
            ).hexdigest()

            latest = db.execute(
                """
                SELECT digest
                FROM versions
                WHERE request_id = ?
                ORDER BY version_id DESC
                LIMIT 1
                """,
                (request_id,),
            ).fetchone()

            if latest and latest[0] == digest:
                counts["unchanged"] += 1
                continue

            kind = "updated" if latest else "first_seen"

            db.execute(
                """
                INSERT INTO versions
                (request_id, run_id, payload, digest, change_type)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    request_id,
                    run_id,
                    payload,
                    digest,
                    kind,
                ),
            )

            counts[kind] += 1

    return {
        "run_id": run_id,
        **counts,
    }


def history(db, request_id):

    records = db.execute(
        """
        SELECT r.captured_at, v.change_type, v.payload
        FROM versions v
        JOIN runs r ON r.run_id = v.run_id
        WHERE v.request_id = ?
        ORDER BY v.version_id
        """,
        (request_id,),
    ).fetchall()

    return [
        {
            "observed_at": date,
            "change_type": kind,
            "record": json.loads(payload),
        }
        for date, kind, payload in records
    ]


def main():

    parser = argparse.ArgumentParser(
        description="CivicReplay public data history platform"
    )

    parser.add_argument(
        "--db",
        default="data/civicreplay.sqlite",
    )

    sub = parser.add_subparsers(
        dest="command",
        required=True,
    )

    ingest = sub.add_parser(
        "capture",
        help="Capture recent service requests",
    )

    ingest.add_argument(
        "--limit",
        type=int,
        default=1000,
    )

    hist = sub.add_parser(
        "history",
        help="Show observed request history",
    )

    hist.add_argument("request_id")

    sub.add_parser(
        "summary",
        help="Show database statistics",
    )

    args = parser.parse_args()

    path = Path(args.db)
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    started = time.perf_counter()

    with connect(path) as db:

        if args.command == "capture":

            records, url = fetch_recent(args.limit)

            report = capture(db, records, url)

            report["elapsed_seconds"] = round(
                time.perf_counter() - started,
                3,
            )

        elif args.command == "history":

            report = history(
                db,
                args.request_id,
            )

        else:

            report = {
                "runs": db.execute(
                    "SELECT count(*) FROM runs"
                ).fetchone()[0],

                "distinct_requests": db.execute(
                    "SELECT count(DISTINCT request_id) FROM versions"
                ).fetchone()[0],

                "stored_versions": db.execute(
                    "SELECT count(*) FROM versions"
                ).fetchone()[0],
            }

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
