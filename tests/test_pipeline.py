import sqlite3
import unittest

from civicreplay import SCHEMA, capture, history


def record(**changes):
    return {"service_request_number": "SIM-101", "status": "Open", "department": "Example",
            "overall_service_request_due": "2026-12-20T00:00:00.000", **changes}


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(SCHEMA)
        self.source = "synthetic test fixture"

    def tearDown(self):
        self.db.close()

    def test_repeat_does_not_duplicate_versions(self):
        first = capture(self.db, [record()], self.source)
        second = capture(self.db, [record()], self.source)
        self.assertEqual(first["first_seen"], 1)
        self.assertEqual(second["unchanged"], 1)
        self.assertEqual(len(history(self.db, "SIM-101")), 1)

    def test_changes_are_preserved_in_history(self):
        capture(self.db, [record()], self.source)
        result = capture(self.db, [record(status="Closed", overall_service_request_due="2026-12-24T00:00:00.000")], self.source)
        self.assertEqual(result["updated"], 1)
        versions = history(self.db, "SIM-101")
        self.assertEqual([v["record"]["status"] for v in versions], ["Open", "Closed"])
        self.assertEqual(versions[0]["record"]["overall_service_request_due"], "2026-12-20T00:00:00.000")

    def test_repeated_transition_is_not_lost(self):
        for status in ("Open", "Closed", "Open"):
            capture(self.db, [record(status=status)], self.source)
        self.assertEqual(len(history(self.db, "SIM-101")), 3)

    def test_missing_rows_are_not_deletions(self):
        capture(self.db, [record()], self.source)
        capture(self.db, [], self.source)
        self.assertEqual(len(history(self.db, "SIM-101")), 1)

    def test_invalid_and_duplicate_records_rejected(self):
        result = capture(self.db, [record(), record(), {}, {"service_request_number": "SIM-102", "status": 7}], self.source)
        self.assertEqual(result["accepted"], 1)
        self.assertEqual(result["rejected"], 3)

    def test_address_not_retained(self):
        capture(self.db, [record(address="synthetic address", lat_long_location="synthetic coords")], self.source)
        self.assertNotIn("address", history(self.db, "SIM-101")[0]["record"])
        self.assertNotIn("lat_long_location", history(self.db, "SIM-101")[0]["record"])


if __name__ == "__main__":
    unittest.main()
