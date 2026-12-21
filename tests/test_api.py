from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient

from api import create_app, read_city
from civicreplay import capture, connect
from sources import DALLAS, CHICAGO

BASE = "/api/v1"
D = BASE + "/cities/dallas"
C = BASE + "/cities/chicago"


def row(id, status="New", kind="Pothole"):
    return {"service_request_number": id, "status": status,
            "service_request_type": kind, "department": "Public Works",
            "update_date": "2026-12-20T12:00:00.000",
            "address": "synthetic private field"}


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        with closing(connect(DALLAS.path(self.directory))) as db:
            capture(db, [row("A"), row("B"), row("C", kind="Sanitation")], DALLAS.url)
            capture(db, [row("A", "Closed"), row("D")], DALLAS.url)
        with closing(connect(CHICAGO.path(self.directory))) as db:
            capture(db, [row("A", "Completed")], CHICAGO.url)
        self.client = TestClient(create_app(self.directory))
        self.addCleanup(self.client.close)

    def test_health_and_openapi(self):
        self.assertEqual(self.client.get(BASE + "/health").json()["status"], "ok")
        schema = self.client.get("/openapi.json").json()
        self.assertIn(BASE + "/cities/{city}/requests", schema["paths"])
        self.assertIn("RequestRecord", schema["components"]["schemas"])
        self.assertEqual(self.client.get("/docs").status_code, 200)

    def test_city_report_isolated(self):
        cities = self.client.get(BASE + "/cities").json()["cities"]
        self.assertEqual([city["distinct_requests"] for city in cities], [4, 1])
        self.assertEqual(cities[1]["source_status_counts"], {"Completed": 1})

    def test_latest_records_and_privacy(self):
        data = self.client.get(D + "/requests").json()
        self.assertEqual(data["as_of_run"], 2)
        self.assertEqual(len(data["items"]), 4)
        a = data["items"][0]["record"]
        self.assertEqual(a["status"], "Closed")
        self.assertNotIn("address", a)
        self.assertEqual(self.client.get(C + "/requests").json()["items"][0]["record"]["status"],
                         "Completed")

    def test_pagination_snapshot_stable_after_new_capture(self):
        path = D + "/requests"
        first = self.client.get(path, params={"limit": 2}).json()
        self.assertEqual(first["next_cursor"], "B")
        with closing(connect(DALLAS.path(self.directory))) as db:
            capture(db, [row("C", "Closed"), row("E")], DALLAS.url)
        second = self.client.get(path, params={"limit": 2, "after": first["next_cursor"],
                                 "as_of_run": first["as_of_run"]}).json()
        self.assertEqual([i["record"]["service_request_number"] for i in second["items"]],
                         ["C", "D"])
        self.assertEqual(second["items"][0]["record"]["status"], "New")
        self.assertIsNone(second["next_cursor"])

    def test_status_filter_uses_latest_observed_version(self):
        data = self.client.get(D + "/requests", params={"status": "New"}).json()
        ids = [i["record"]["service_request_number"] for i in data["items"]]
        self.assertEqual(ids, ["B", "C", "D"])

    def test_search_is_literal_and_parameterized(self):
        data = self.client.get(D + "/requests", params={"q": "sanitation"}).json()
        self.assertEqual([i["record"]["service_request_number"] for i in data["items"]], ["C"])
        for query in ("%", "' OR 1=1 --"):
            self.assertEqual(self.client.get(D + "/requests", params={"q": query}).json()["items"], [])

    def test_history_pages_and_boundary(self):
        path = D + "/requests/A/history"
        first = self.client.get(path, params={"limit": 1}).json()
        self.assertEqual(first["items"][0]["record"]["status"], "New")
        second = self.client.get(path, params={"after_version": first["next_cursor"],
                                             "as_of_run": first["as_of_run"]}).json()
        self.assertEqual(second["items"][0]["record"]["status"], "Closed")
        self.assertIsNone(second["next_cursor"])
        old = self.client.get(path, params={"as_of_run": 1}).json()
        self.assertEqual(len(old["items"]), 1)

    def test_runs_cursor(self):
        first = self.client.get(D + "/runs", params={"limit": 1}).json()
        self.assertEqual(first["items"][0]["run_id"], 2)
        second = self.client.get(D + "/runs", params={"before": first["next_cursor"]}).json()
        self.assertEqual(second["items"][0]["run_id"], 1)

    def test_compare_observed_runs(self):
        data = self.client.get(D + "/changes").json()
        self.assertEqual(data["changed_at_endpoints"], 1)
        self.assertEqual(data["first_observed_between_runs"], 1)
        self.assertEqual(data["observed_update_events"], 1)
        self.assertEqual(data["fields_changed"]["status"], 1)

    def test_validation_and_not_found(self):
        for endpoint in (D + "/requests?limit=0", D + "/requests?limit=101",
                         D + "/changes?from_run=1", D + "/changes?from_run=2&to_run=1"):
            self.assertEqual(self.client.get(endpoint).status_code, 422)
        for endpoint in (BASE + "/cities/unknown/requests", D + "/requests?as_of_run=999",
                         D + "/requests/absent/history", D + "/requests/D/history?as_of_run=1"):
            self.assertEqual(self.client.get(endpoint).status_code, 404)
        self.assertEqual(self.client.get(C + "/changes").status_code, 409)

    def test_no_write_routes_and_read_only_database(self):
        path = DALLAS.path(self.directory)
        before = path.read_bytes()
        self.client.get(D + "/requests")
        self.assertEqual(self.client.post(D + "/requests", json=row("E")).status_code, 405)
        with read_city(DALLAS, self.directory) as db:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM runs")
        self.assertEqual(path.read_bytes(), before)

    def test_missing_db_not_created(self):
        CHICAGO.path(self.directory).unlink()
        self.assertEqual(self.client.get(C + "/requests").status_code, 404)
        self.assertFalse(CHICAGO.path(self.directory).exists())

    def test_corrupt_database_error_is_sanitized(self):
        CHICAGO.path(self.directory).write_text("not a database", encoding="utf-8")
        response = self.client.get(C + "/requests")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "City database unavailable.")
        self.assertEqual(self.client.get(D + "/requests").status_code, 200)

    def test_wrong_city_database_rejected(self):
        CHICAGO.path(self.directory).write_bytes(DALLAS.path(self.directory).read_bytes())
        self.assertEqual(self.client.get(C + "/requests").status_code, 503)


if __name__ == "__main__":
    unittest.main()
