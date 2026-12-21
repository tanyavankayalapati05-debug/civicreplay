import contextlib
import io
import json
from pathlib import Path
import sqlite3
import ssl
import tempfile
import unittest
from urllib.error import HTTPError, URLError

from collector import run_cycle, run_schedule


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "data.sqlite"
        self.log = Path(self.temp.name) / "runs.jsonl"
        self.waits = []
        self.record = {"service_request_number": "SIM-1", "status": "New"}

    def fetch(self, limit):
        return [self.record], "https://example.invalid/test"

    def count(self, table):
        with contextlib.closing(sqlite3.connect(self.db)) as db:
            return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    def test_success_and_duplicate_prevention(self):
        first = run_cycle(self.db, fetch=self.fetch, sleep=self.waits.append)
        second = run_cycle(self.db, fetch=self.fetch, sleep=self.waits.append)
        self.assertEqual(first["status"], "success")
        self.assertEqual(first["first_seen"], 1)
        self.assertEqual(second["unchanged"], 1)
        self.assertEqual(self.count("runs"), 2)
        self.assertEqual(self.count("versions"), 1)

    def test_transient_failure_recovered(self):
        failures = iter([TimeoutError("temporary"), URLError(ConnectionResetError("reset"))])
        def fetch(limit):
            error = next(failures, None)
            if error:
                raise error
            return self.fetch(limit)
        report = run_cycle(self.db, fetch=fetch, sleep=self.waits.append)
        self.assertEqual(report["status"], "success")
        self.assertEqual(report["attempts"], 3)
        self.assertEqual(self.waits, [1, 2])
        self.assertEqual(self.count("runs"), 1)

    def test_exhausted_retries_no_database_write(self):
        def fetch(limit):
            raise TimeoutError("temporary")
        report = run_cycle(self.db, fetch=fetch, sleep=self.waits.append)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["attempts"], 3)
        self.assertFalse(self.db.exists())
        self.assertEqual(self.waits, [1, 2])

    def test_rate_limit_no_immediate_retry(self):
        def fetch(limit):
            raise HTTPError("https://example.invalid", 429, "Rate limited", {}, None)
        report = run_cycle(self.db, fetch=fetch, sleep=self.waits.append)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["attempts"], 1)
        self.assertEqual(self.waits, [])
        self.assertFalse(self.db.exists())

    def test_tls_failure_no_retry(self):
        def fetch(limit):
            raise URLError(ssl.SSLCertVerificationError("certificate verify failed"))
        report = run_cycle(self.db, fetch=fetch, sleep=self.waits.append)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["attempts"], 1)
        self.assertFalse(self.db.exists())

    def test_storage_failure_not_retried(self):
        self.db.write_text("not a database", encoding="utf-8")
        report = run_cycle(self.db, fetch=self.fetch, sleep=self.waits.append)
        self.assertEqual(report["stage"], "storage")
        self.assertEqual(report["attempts"], 1)
        self.assertEqual(self.waits, [])

    def test_scheduled_cycles_and_log(self):
        with contextlib.redirect_stdout(io.StringIO()):
            code = run_schedule(self.db, self.log, cycles=2, interval=10,
                                fetch=self.fetch, sleep=self.waits.append)
        reports = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(code, 0)
        self.assertEqual([entry["cycle"] for entry in reports], [1, 2])
        self.assertEqual(self.waits, [10])
        self.assertEqual(reports[1]["unchanged"], 1)

    def test_schedule_stops_on_failure(self):
        def fetch(limit):
            raise ValueError("Malformed response")
        with contextlib.redirect_stdout(io.StringIO()):
            code = run_schedule(self.db, self.log, cycles=3, interval=10,
                                fetch=fetch, sleep=self.waits.append)
        reports = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(code, 1)
        self.assertEqual(len(reports), 1)
        self.assertEqual(reports[0]["status"], "failed")
        self.assertEqual(self.waits, [])


if __name__ == "__main__":
    unittest.main()
