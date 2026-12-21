"""One local overview of all configured city datasets, without mixing IDs."""
import argparse
from collections import Counter
from contextlib import closing
import json
import sqlite3

from civicreplay import assert_source
from sources import SOURCES


def report_city(source, data_dir="data"):
    path = source.path(data_dir)
    result = {"city": source.label, "source": source.key}
    if not path.is_file():
        return {**result, "state": "not_collected"}
    # Read-only connection: reporting never creates or changes a database.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        assert_source(db, source.url)
        runs, latest_observation = db.execute(
            "SELECT count(*), max(captured_at) FROM runs"
        ).fetchone()
        versions = db.execute("SELECT count(*) FROM versions").fetchone()[0]
        statuses = Counter()
        for (payload,) in db.execute("""
            SELECT v.payload FROM versions v
            JOIN (SELECT MAX(version_id) AS id FROM versions GROUP BY request_id) latest
            ON v.version_id=latest.id
        """):
            status = json.loads(payload).get("status")
            statuses[status or "Unknown"] += 1
        checkpoint = None
        if db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='ingestion_checkpoints'"
        ).fetchone():
            row = db.execute(
                "SELECT watermark FROM ingestion_checkpoints WHERE source=?", (source.url,)
            ).fetchone()
            checkpoint = row[0] if row else None
    return {
        **result, "state": "collected" if runs else "not_collected",
        "runs": runs, "last_observed_at_utc": latest_observation,
        "source_watermark": checkpoint,
        "distinct_requests": sum(statuses.values()),
        "stored_versions": versions,
        "source_status_counts": dict(sorted(statuses.items())),
        "due_date_field_available": "overall_service_request_due" in dict(source.mapping)
    }


def build_report(data_dir="data"):
    cities = []
    for source in SOURCES.values():
        try:
            cities.append(report_city(source, data_dir))
        except (sqlite3.Error, OSError, ValueError) as error:
            cities.append({"city": source.label, "source": source.key,
                           "state": "error", "error": str(error)})
    return {
        "coverage": "Observed records only; city windows and status definitions may differ.",
        "cities": cities
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default="data")
    args = parser.parse_args()
    report = build_report(args.data_dir)
    print(json.dumps(report, indent=2))
    return int(any(city["state"] == "error" for city in report["cities"]))


if __name__ == "__main__":
    raise SystemExit(main())
