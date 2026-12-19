
import argparse
import json
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from civicreplay import connect


def parse_date(value):
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def build_report(db, report_date=None):

    report_date = report_date or date.today()

    rows = db.execute("""
        SELECT v.payload
        FROM versions v
        JOIN (
            SELECT request_id, MAX(version_id) AS latest_id
            FROM versions
            GROUP BY request_id
        ) latest ON v.version_id = latest.latest_id
    """).fetchall()

    statuses = Counter()
    departments = Counter()
    request_types = Counter()

    resolution_hours = []

    closed = 0
    not_closed = 0
    unknown = 0
    overdue = 0
    missing_due = 0

    for (payload,) in rows:

        record = json.loads(payload)

        status = (record.get("status") or "").strip().lower()
        department = (record.get("department") or "").strip()
        request_type = (
            record.get("service_request_type") or ""
        ).strip()

        statuses[status or "unknown"] += 1
        departments[department or "Unknown"] += 1
        request_types[request_type or "Unknown"] += 1

        base_status = status.split("(", 1)[0].strip()

        if base_status == "closed":

            closed += 1

            if status != "closed":
                continue

            created = parse_date(
                record.get("created_date")
            )

            resolved = parse_date(
                record.get("closed_date")
            )

            if created is not None and resolved is not None:

                try:
                    hours = (
                        resolved - created
                    ).total_seconds() / 3600

                    if hours >= 0:
                        resolution_hours.append(hours)

                except TypeError:
                    pass

        elif base_status in {"open", "new", "in progress"}:

            not_closed += 1

            due = parse_date(
                record.get("overall_service_request_due")
            )

            if due is None:
                missing_due += 1

            elif due.date() < report_date:
                overdue += 1

        else:
            unknown += 1

    return {
        "report_date": report_date.isoformat(),
        "total_requests": len(rows),
        "closed_requests": closed,
        "open_or_in_progress": not_closed,
        "unknown_or_other_status": unknown,
        "overdue_open_requests": overdue,
        "open_missing_or_invalid_due_date": missing_due,

        "average_resolution_hours": (
            round(
                sum(resolution_hours) / len(resolution_hours),
                2,
            )
            if resolution_hours else None
        ),

        "resolution_sample_size": len(resolution_hours),

        "requests_by_status": dict(
            sorted(statuses.items())
        ),

        "requests_by_department": dict(
            departments.most_common()
        ),

        "top_reported_issues": dict(
            request_types.most_common(5)
        ),
    }


def main():

    parser = argparse.ArgumentParser(
        description="CivicReplay Analytics Engine"
    )

    parser.add_argument(
        "--db",
        default="data/civicreplay.sqlite",
    )

    parser.add_argument(
        "--report-date",
        type=date.fromisoformat,
    )

    args = parser.parse_args()

    if not Path(args.db).is_file():
        parser.error(
            "Database not found. Run the capture command first."
        )

    with connect(args.db) as db:

        report = build_report(
            db,
            args.report_date,
        )

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
