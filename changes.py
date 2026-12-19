
import argparse
import json

from collections import Counter
from pathlib import Path
from civicreplay import connect


def state_at(db, run_id):

    rows = db.execute("""
        SELECT v.request_id, v.payload
        FROM versions v
        JOIN (
            SELECT request_id, MAX(version_id) AS latest_id
            FROM versions
            WHERE run_id <= ?
            GROUP BY request_id
        ) latest ON v.version_id = latest.latest_id
    """, (run_id,)).fetchall()

    return {
        request_id: json.loads(payload)
        for request_id, payload in rows
    }


def compare_runs(db, from_run, to_run, example_limit=5):

    if from_run >= to_run:
        raise ValueError(
            "The starting run must precede the ending run."
        )

    if not 0 <= example_limit <= 20:
        raise ValueError(
            "Example limit must be between 0 and 20."
        )

    timestamps = dict(
        db.execute(
            """
            SELECT run_id, captured_at
            FROM runs
            WHERE run_id IN (?, ?)
            """,
            (from_run, to_run),
        ).fetchall()
    )

    if from_run not in timestamps or to_run not in timestamps:
        raise ValueError(
            "Both capture runs must exist."
        )

    before = state_at(db, from_run)
    after = state_at(db, to_run)

    first_observed = len(
        after.keys() - before.keys()
    )

    changed = 0
    field_counts = Counter()
    examples = []

    for request_id in sorted(
        before.keys() & after.keys()
    ):

        old = before[request_id]
        new = after[request_id]

        differences = {
            field: {
                "before": old.get(field),
                "after": new.get(field),
            }
            for field in sorted(old.keys() | new.keys())
            if field != "service_request_number"
            and old.get(field) != new.get(field)
        }

        if differences:

            changed += 1
            field_counts.update(differences.keys())

            if len(examples) < example_limit:

                examples.append({
                    "request_id": request_id,
                    "fields_changed": differences,
                })

    update_events = db.execute("""
        SELECT COUNT(*)
        FROM versions
        WHERE run_id > ?
          AND run_id <= ?
          AND change_type = 'updated'
    """, (from_run, to_run)).fetchone()[0]

    return {
        "from_run": from_run,
        "from_observed_at": timestamps[from_run],
        "to_run": to_run,
        "to_observed_at": timestamps[to_run],

        "previously_observed_requests": len(before),
        "total_observed_requests": len(after),

        "first_observed_between_runs": first_observed,
        "changed_at_endpoints": changed,

        "unchanged_at_endpoints": (
            len(before.keys() & after.keys()) - changed
        ),

        "observed_update_events": update_events,

        "fields_changed": dict(
            field_counts.most_common()
        ),

        "examples": examples,
    }


def main():

    parser = argparse.ArgumentParser(
        description="CivicReplay Historical Change Engine"
    )

    parser.add_argument(
        "--db",
        default="data/civicreplay.sqlite",
    )

    parser.add_argument("--from-run", type=int)
    parser.add_argument("--to-run", type=int)
    parser.add_argument("--examples", type=int, default=5)

    args = parser.parse_args()

    if not Path(args.db).is_file():
        parser.error(
            "Database not found. Run the capture command first."
        )

    if (args.from_run is None) != (args.to_run is None):
        parser.error(
            "Supply both --from-run and --to-run, or neither."
        )

    with connect(args.db) as db:

        if args.from_run is None:

            runs = db.execute("""
                SELECT run_id
                FROM runs
                ORDER BY run_id DESC
                LIMIT 2
            """).fetchall()

            if len(runs) < 2:
                parser.error(
                    "At least two completed captures are required."
                )

            from_run = runs[1][0]
            to_run = runs[0][0]

        else:

            from_run = args.from_run
            to_run = args.to_run

        try:

            report = compare_runs(
                db,
                from_run,
                to_run,
                args.examples,
            )

        except ValueError as error:
            parser.error(str(error))

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
