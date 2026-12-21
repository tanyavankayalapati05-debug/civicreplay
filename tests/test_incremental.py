from contextlib import closing
from datetime import datetime
import sqlite3
import unittest

from civicreplay import capture, connect, SOURCE
from incremental import (
    page_params, read_checkpoint, row_key, stamp, sync, timestamp
)


def record(number, date="2026-12-20T12:00:00.000", status="New"):
    return {
        "service_request_number": number,
        "update_date": date,
        "status": status
    }


class FakeAPI:
    """Return a scripted upper boundary and pages; no network needed."""
    def __init__(self, responses):
        self.responses = iter(responses)
        self.requests = []

    def __call__(self, params):
        self.requests.append(params)
        item = next(self.responses)
        if isinstance(item, Exception):
            raise item
        return item


class IncrementalTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)

    def count(self, table):
        return self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def test_pagination_same_timestamp(self):
        a, b, c = [record(n) for n in ["A", "B", "C"]]
        api = FakeAPI([[c], [a, b], [c]])
        result = sync(self.db, page_size=2, query=api)
        self.assertEqual(result["pages"], 2)
        self.assertEqual(result["first_seen"], 3)
        self.assertEqual(result["checkpoint"], c["update_date"])
        self.assertIn("service_request_number > 'B'", api.requests[2]["$where"])
        self.assertEqual(read_checkpoint(self.db)["last_run_id"], 1)

    def test_initial_lookback_and_overlap(self):
        a = record("A")
        initial = FakeAPI([[a], [a]])
        sync(self.db, query=initial, lookback_hours=2)
        self.assertIn("2026-12-20T10:00:00.000", initial.requests[1]["$where"])
        b = record("B", "2026-12-20T13:00:00.000")
        next_run = FakeAPI([[b], [a, b]])
        result = sync(self.db, query=next_run, overlap_minutes=30)
        self.assertIn("2026-12-20T11:30:00.000", next_run.requests[1]["$where"])
        self.assertEqual(result["unchanged"], 1)
        self.assertEqual(result["first_seen"], 1)
        self.assertEqual(read_checkpoint(self.db)["watermark"], b["update_date"])

    def test_updates_preserve_history(self):
        a = record("A")
        sync(self.db, query=FakeAPI([[a], [a]]))
        b = record("A", "2026-12-20T12:05:00.000", "Closed")
        report = sync(self.db, query=FakeAPI([[b], [b]]))
        self.assertEqual(report["updated"], 1)
        self.assertEqual(self.count("versions"), 2)

    def test_page_failure_does_not_advance_existing_checkpoint(self):
        a = record("A")
        sync(self.db, query=FakeAPI([[a], [a]]))
        before = read_checkpoint(self.db)
        b = record("B", "2026-12-20T12:05:00.000")
        with self.assertRaises(TimeoutError):
            sync(self.db, page_size=1, query=FakeAPI([[b], [b], TimeoutError("failed")]))
        self.assertEqual(read_checkpoint(self.db), before)
        self.assertEqual(self.count("runs"), 1)
        self.assertEqual(self.count("versions"), 1)
        # Retry begins from the same durable boundary.
        result = sync(self.db, query=FakeAPI([[b], [b]]))
        self.assertEqual(result["first_seen"], 1)

    def test_page_budget_does_not_commit_partial_window(self):
        a, b = record("A"), record("B")
        with self.assertRaisesRegex(ValueError, "Page budget"):
            sync(self.db, page_size=1, max_pages=1, query=FakeAPI([[b], [a], [b]]))
        self.assertIsNone(read_checkpoint(self.db))
        self.assertEqual(self.count("runs"), 0)

    def test_full_last_page_with_empty_probe(self):
        a = record("A")
        report = sync(self.db, page_size=1, max_pages=1,
                      query=FakeAPI([[a], [a], []]))
        self.assertEqual(report["first_seen"], 1)

    def test_nonadvancing_page_rejected(self):
        a = record("A")
        with self.assertRaisesRegex(ValueError, "strict key order"):
            sync(self.db, page_size=1, query=FakeAPI([[a], [a], [a]]))
        self.assertEqual(self.count("runs"), 0)

    def test_invalid_data_does_not_commit(self):
        a = record("A")
        bad = {**a, "status": 123}
        with self.assertRaises(ValueError):
            sync(self.db, query=FakeAPI([[a], [bad]]))
        self.assertIsNone(read_checkpoint(self.db))
        self.assertEqual(self.count("runs"), 0)

    def test_checkpoint_and_versions_roll_back_together(self):
        def fail_checkpoint(db, run_id, counts):
            db.execute(
                "INSERT INTO ingestion_checkpoints VALUES(?,?,?)",
                (SOURCE, "2026-12-20T12:00:00.000", run_id)
            )
            raise RuntimeError("simulated failure before commit")
        read_checkpoint(self.db)
        with self.assertRaises(RuntimeError):
            capture(self.db, [record("A")], "test", before_commit=fail_checkpoint)
        self.assertIsNone(read_checkpoint(self.db))
        self.assertEqual(self.count("versions"), 0)
        self.assertEqual(self.count("runs"), 0)

    def test_backward_watermark_rejected(self):
        a = record("A")
        sync(self.db, query=FakeAPI([[a], [a]]))
        older = record("B", "2026-12-20T11:00:00.000")
        with self.assertRaisesRegex(ValueError, "backwards"):
            sync(self.db, query=FakeAPI([[older]]))
        self.assertEqual(self.count("runs"), 1)

    def test_cursor_escapes_apostrophe_and_rejects_timezone(self):
        date = timestamp("2026-12-20T12:00:00.000")
        where = page_params(date, date, (date, "O'Neil"), 10)["$where"]
        self.assertIn("O''Neil", where)
        with self.assertRaises(ValueError):
            timestamp("2026-12-20T12:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
