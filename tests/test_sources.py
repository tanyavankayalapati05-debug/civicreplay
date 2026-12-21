from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from civicreplay import capture, connect, history
from incremental import page_params, read_checkpoint, sync
from source_report import build_report
from sources import DALLAS, CHICAGO


DATE = "2026-12-20T12:00:00.000"


def chicago_record(id="SAME", status="Completed"):
    return {
        "sr_number": id, "last_modified_date": DATE,
        "sr_type": "Example", "owner_department": "Example department",
        "status": status, "street_address": "synthetic address",
        "latitude": 1.0
    }


def run(db, source, row):
    pages = iter([[row], [row]])
    return sync(db, source=source, query=lambda _: next(pages))


class SourceTests(unittest.TestCase):
    def test_normalization_and_privacy(self):
        record = CHICAGO.normalize(chicago_record())
        self.assertEqual(record["service_request_number"], "SAME")
        self.assertEqual(record["update_date"], DATE)
        self.assertEqual(record["status"], "Completed")
        self.assertIsNone(record["overall_service_request_due"])
        self.assertNotIn("street_address", record)
        self.assertNotIn("latitude", record)

    def test_native_query_and_cursor(self):
        date = datetime.fromisoformat(DATE)
        params = page_params(date, date, (date, "SAME"), 10, CHICAGO)
        self.assertIn("last_modified_date", params["$order"])
        self.assertIn("sr_number > 'SAME'", params["$where"])
        self.assertNotIn("street_address", params["$select"])
        self.assertNotIn("latitude", params["$select"])

    def test_chicago_repeat_and_history(self):
        with closing(connect(":memory:")) as db:
            self.assertEqual(run(db, CHICAGO, chicago_record())["first_seen"], 1)
            self.assertEqual(run(db, CHICAGO, chicago_record())["unchanged"], 1)
            self.assertEqual(read_checkpoint(db, CHICAGO)["last_run_id"], 2)
            self.assertEqual(len(history(db, "SAME")), 1)

    def test_mismatched_sources_blocked(self):
        with closing(connect(":memory:")) as db:
            run(db, CHICAGO, chicago_record())
            with self.assertRaisesRegex(ValueError, "different source"):
                run(db, DALLAS, {"service_request_number": "SAME", "update_date": DATE})
            with self.assertRaisesRegex(ValueError, "different source"):
                capture(db, [], DALLAS.url)
            self.assertEqual(db.execute("SELECT count(*) FROM runs").fetchone()[0], 1)

    def test_same_ids_independent_and_overview(self):
        with TemporaryDirectory() as directory:
            with closing(connect(DALLAS.path(directory))) as db:
                run(db, DALLAS, {"service_request_number": "SAME",
                                "update_date": DATE, "status": "New"})
            with closing(connect(CHICAGO.path(directory))) as db:
                run(db, CHICAGO, chicago_record())
            cities = build_report(directory)["cities"]
            self.assertEqual([c["distinct_requests"] for c in cities], [1, 1])
            self.assertEqual(cities[0]["source_status_counts"], {"New": 1})
            self.assertEqual(cities[1]["source_status_counts"], {"Completed": 1})
            self.assertFalse(cities[1]["due_date_field_available"])

    def test_legacy_dallas_runs_remain_compatible(self):
        with closing(connect(":memory:")) as db:
            row = {"service_request_number": "SAME", "update_date": DATE}
            capture(db, [row], DALLAS.url + "?old_query=1")
            result = run(db, DALLAS, row)
            self.assertEqual(result["unchanged"], 1)
            self.assertEqual(result["run_id"], 2)

    def test_missing_db_is_not_created_by_report(self):
        with TemporaryDirectory() as directory:
            cities = build_report(directory)["cities"]
            self.assertEqual([c["state"] for c in cities], ["not_collected"] * 2)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_corrupt_city_does_not_hide_other_city(self):
        with TemporaryDirectory() as directory:
            CHICAGO.path(directory).write_text("not a database")
            cities = build_report(directory)["cities"]
            self.assertEqual(cities[0]["state"], "not_collected")
            self.assertEqual(cities[1]["state"], "error")


if __name__ == "__main__":
    unittest.main()
