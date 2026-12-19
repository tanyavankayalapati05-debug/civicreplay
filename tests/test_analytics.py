
import sqlite3
import unittest

from datetime import date
from analytics import build_report
from civicreplay import SCHEMA, capture


class AnalyticsTests(unittest.TestCase):

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(SCHEMA)
        self.report_date = date(2026, 12, 19)

    def tearDown(self):
        self.db.close()

    def record(self, request_id, **changes):
        return {
            "service_request_number": request_id,
            "status": "Open",
            "department": "Public Works",
            "service_request_type": "Pothole",
            "created_date": "2026-12-10T10:00:00",
            "overall_service_request_due":
                "2026-12-15T10:00:00",
            **changes,
        }

    def test_latest_version_only(self):

        capture(
            self.db,
            [self.record("SIM-1")],
            "test",
        )

        capture(
            self.db,
            [
                self.record(
                    "SIM-1",
                    status="Closed",
                    closed_date="2026-12-11T10:00:00",
                )
            ],
            "test",
        )

        report = build_report(
            self.db,
            self.report_date,
        )

        self.assertEqual(report["total_requests"], 1)
        self.assertEqual(report["closed_requests"], 1)
        self.assertEqual(report["open_or_in_progress"], 0)
        self.assertEqual(
            report["average_resolution_hours"],
            24.0,
        )

    def test_overdue_and_missing_due_date(self):

        capture(
            self.db,
            [
                self.record("SIM-1"),
                self.record(
                    "SIM-2",
                    overall_service_request_due=None,
                ),
                self.record(
                    "SIM-3",
                    overall_service_request_due=
                        "2026-12-19T10:00:00",
                ),
            ],
            "test",
        )

        report = build_report(
            self.db,
            self.report_date,
        )

        self.assertEqual(report["overdue_open_requests"], 1)
        self.assertEqual(
            report["open_missing_or_invalid_due_date"],
            1,
        )
        self.assertEqual(report["open_or_in_progress"], 3)

    def test_invalid_resolution_and_unknown_status(self):

        capture(
            self.db,
            [
                self.record(
                    "SIM-1",
                    status="Closed",
                    closed_date="2026-12-09T10:00:00",
                ),
                self.record(
                    "SIM-2",
                    status=None,
                ),
            ],
            "test",
        )

        report = build_report(
            self.db,
            self.report_date,
        )

        self.assertEqual(
            report["unknown_or_other_status"],
            1,
        )
        self.assertEqual(report["resolution_sample_size"], 0)
        self.assertIsNone(report["average_resolution_hours"])

    def test_source_status_variants(self):

        capture(
            self.db,
            [
                self.record(
                    "SIM-1",
                    status="Closed (Duplicate)",
                ),
                self.record(
                    "SIM-2",
                    status="Closed (Transferred)",
                ),
                self.record(
                    "SIM-3",
                    status="In Progress (Duplicate)",
                ),
                self.record(
                    "SIM-4",
                    status="Unexpected Status",
                ),
            ],
            "test",
        )

        report = build_report(
            self.db,
            self.report_date,
        )

        self.assertEqual(report["closed_requests"], 2)
        self.assertEqual(report["open_or_in_progress"], 1)
        self.assertEqual(report["overdue_open_requests"], 1)
        self.assertEqual(
            report["unknown_or_other_status"],
            1,
        )
        self.assertEqual(report["resolution_sample_size"], 0)

    def test_empty_database(self):

        report = build_report(
            self.db,
            self.report_date,
        )

        self.assertEqual(report["total_requests"], 0)
        self.assertIsNone(report["average_resolution_hours"])


if __name__ == "__main__":
    unittest.main()
