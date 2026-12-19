
import sqlite3
import unittest

from changes import compare_runs
from civicreplay import SCHEMA, capture


class ChangeTests(unittest.TestCase):

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(SCHEMA)

    def tearDown(self):
        self.db.close()

    def record(self, request_id="SIM-1", **changes):
        return {
            "service_request_number": request_id,
            "status": "Open",
            "overall_service_request_due":
                "2026-12-20T00:00:00",
            **changes,
        }

    def test_changed_fields(self):

        capture(
            self.db,
            [self.record()],
            "test",
        )

        capture(
            self.db,
            [
                self.record(
                    status="Closed",
                    overall_service_request_due=
                        "2026-12-24T00:00:00",
                )
            ],
            "test",
        )

        result = compare_runs(self.db, 1, 2)

        self.assertEqual(
            result["changed_at_endpoints"], 1
        )

        self.assertEqual(
            result["observed_update_events"], 1
        )

        self.assertEqual(
            result["fields_changed"],
            {
                "overall_service_request_due": 1,
                "status": 1,
            },
        )

        self.assertEqual(
            result["examples"][0]["fields_changed"]["status"],
            {
                "before": "Open",
                "after": "Closed",
            },
        )

    def test_repeat_and_new_request(self):

        capture(
            self.db,
            [self.record()],
            "test",
        )

        capture(
            self.db,
            [
                self.record(),
                self.record("SIM-2"),
            ],
            "test",
        )

        result = compare_runs(self.db, 1, 2)

        self.assertEqual(
            result["unchanged_at_endpoints"], 1
        )

        self.assertEqual(
            result["first_observed_between_runs"], 1
        )

        self.assertEqual(
            result["changed_at_endpoints"], 0
        )

    def test_missing_record_not_a_deletion(self):

        capture(
            self.db,
            [self.record()],
            "test",
        )

        capture(
            self.db,
            [],
            "test",
        )

        result = compare_runs(self.db, 1, 2)

        self.assertEqual(
            result["total_observed_requests"], 1
        )

        self.assertEqual(
            result["unchanged_at_endpoints"], 1
        )

    def test_reverted_change_counted_as_observed_events(self):

        capture(
            self.db,
            [self.record()],
            "test",
        )

        capture(
            self.db,
            [self.record(status="Closed")],
            "test",
        )

        capture(
            self.db,
            [self.record()],
            "test",
        )

        result = compare_runs(self.db, 1, 3)

        self.assertEqual(
            result["changed_at_endpoints"], 0
        )

        self.assertEqual(
            result["observed_update_events"], 2
        )

    def test_invalid_runs(self):

        capture(
            self.db,
            [self.record()],
            "test",
        )

        with self.assertRaises(ValueError):
            compare_runs(self.db, 1, 2)

        with self.assertRaises(ValueError):
            compare_runs(self.db, 1, 1)


if __name__ == "__main__":
    unittest.main()
