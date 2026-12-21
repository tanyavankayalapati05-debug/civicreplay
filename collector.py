
"""CivicReplay: automated snapshot collection and operational logging."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import ssl
import time
from urllib.error import HTTPError, URLError

from civicreplay import capture, connect, fetch_recent


def retryable(error):
    if isinstance(error, HTTPError):
        return error.code in {408, 500, 502, 503, 504}

    if isinstance(error, URLError):
        return isinstance(
            error.reason, (TimeoutError, ConnectionError)
        )

    return (
        isinstance(error, (TimeoutError, ConnectionError))
        and not isinstance(error, ssl.SSLError)
    )


def run_cycle(
    db_path,
    limit=1000,
    attempts=3,
    *,
    fetch=fetch_recent,
    sleep=time.sleep
):
    if not 1 <= limit <= 10000 or not 1 <= attempts <= 5:
        raise ValueError(
            "limit must be 1–10000 and attempts must be 1–5"
        )

    started = time.perf_counter()

    result = {
        "started_at": datetime.now(timezone.utc).isoformat()
    }

    for attempt in range(1, attempts + 1):
        result["attempts"] = attempt

        try:
            rows, source_url = fetch(limit)

        except (URLError, OSError, ValueError) as error:
            if isinstance(error, HTTPError):
                error.close()

            if attempt < attempts and retryable(error):
                sleep(2 ** (attempt - 1))
                continue

            result.update(
                status="failed",
                stage="fetch",
                error_type=type(error).__name__,
                error=str(error)
            )
            break

        try:
            path = Path(db_path)
            path.parent.mkdir(parents=True, exist_ok=True)

            with closing(connect(path)) as db:
                counts = capture(db, rows, source_url)

            result.update(status="success", **counts)

        except (sqlite3.Error, OSError, ValueError) as error:
            result.update(
                status="failed",
                stage="storage",
                error_type=type(error).__name__,
                error=str(error)
            )

        break

    result["finished_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    result["elapsed_seconds"] = round(
        time.perf_counter() - started, 3
    )

    return result


def append_log(path, report):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("a", encoding="utf-8") as log:
        log.write(
            json.dumps(report, ensure_ascii=False) + "\n"
        )


def run_schedule(
    db_path,
    log_path,
    *,
    cycles=1,
    interval=900,
    limit=1000,
    attempts=3,
    fetch=fetch_recent,
    sleep=time.sleep
):
    if (
        not 1 <= cycles <= 1000
        or not 1 <= interval
        or not 1 <= attempts <= 5
        or not 1 <= limit <= 10000
    ):
        raise ValueError(
            "cycles must be 1–1000, interval positive, "
            "attempts 1–5, limit 1–10000"
        )

    failed = False

    for number in range(1, cycles + 1):
        report = run_cycle(
            db_path,
            limit,
            attempts,
            fetch=fetch,
            sleep=sleep
        )

        report["cycle"] = number

        append_log(log_path, report)

        print(
            json.dumps(report, indent=2),
            flush=True
        )

        failed |= report["status"] != "success"

        if report["status"] == "failed":
            break

        if number < cycles:
            sleep(interval)

    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "--db",
        default="data/civicreplay.sqlite"
    )

    parser.add_argument(
        "--log",
        default="data/collector_runs.jsonl"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=1000
    )

    parser.add_argument(
        "--attempts",
        type=int,
        default=3
    )

    parser.add_argument(
        "--cycles",
        type=int,
        default=1
    )

    parser.add_argument(
        "--interval-seconds",
        type=int,
        default=900
    )

    args = parser.parse_args()

    if Path(args.db).resolve() == Path(args.log).resolve():
        parser.error(
            "Database and log must be different files."
        )

    try:
        return run_schedule(
            args.db,
            args.log,
            cycles=args.cycles,
            interval=args.interval_seconds,
            limit=args.limit,
            attempts=args.attempts
        )

    except ValueError as error:
        parser.error(str(error))

    except KeyboardInterrupt:
        print("Collector stopped.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
