from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient
from api import create_app
from civicreplay import capture, connect
from sources import DALLAS, CHICAGO

BASE = "/api/v1/cities/dallas/replay"


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        directory = Path(self.temp.name)
        self.path = DALLAS.path(directory)
        with closing(connect(self.path)) as db:
            capture(db, [
                {"service_request_number":"A","status":"Open","department":"D"},
                {"service_request_number":"B","status":"Open","department":"D"},
                {"service_request_number":"C","status":"Closed"},
                {"service_request_number":"M","status":None},
            ], DALLAS.url)
            capture(db, [
                {"service_request_number":"A","status":"Closed","department":"D"},
                {"service_request_number":"B","status":"Open","department":"E"},
                {"service_request_number":"N","status":None},
                {"service_request_number":"Z","status":"Open"},
            ], DALLAS.url)
            capture(db, [{"service_request_number":"A","status":"Open","department":"D"}], DALLAS.url)
        with closing(connect(CHICAGO.path(directory))) as db:
            capture(db, [{"service_request_number":"A","status":"Completed"}], CHICAGO.url)
        self.client = TestClient(create_app(directory))
        self.addCleanup(self.client.close)

    def test_flow_totals_and_categories(self):
        report = self.client.get(BASE,params={"from_run":1,"to_run":2}).json()
        self.assertEqual(report["before_observed"],4)
        self.assertEqual(report["after_observed"],6)
        self.assertEqual(report["counts"],{"first_observed":2,"status_changed":1,"other_changed":1,"unchanged":2})
        self.assertEqual(sum(f["count"] for f in report["flows"]),6)
        self.assertEqual(report["observed_update_events"],2)

    def test_missing_rows_are_not_deletions(self):
        report = self.client.get(BASE,params={"from_run":1,"to_run":2}).json()
        unchanged = self.client.get(BASE+"/requests",params={"from_run":1,"to_run":2,"kind":"unchanged"}).json()
        self.assertEqual([r["request_id"] for r in unchanged["items"]],["C","M"])
        self.assertEqual(report["counts"]["unchanged"],2)

    def test_missing_status_separate_from_first_observed(self):
        report = self.client.get(BASE,params={"from_run":1,"to_run":2}).json()
        groups = [f for f in report["flows"] if f["to_status"] is None]
        self.assertEqual(len(groups),2)
        self.assertNotEqual(groups[0]["id"],groups[1]["id"])
        self.assertEqual({g["first_observed"] for g in groups},{True,False})

    def test_request_evidence_flow_filter(self):
        report = self.client.get(BASE,params={"from_run":1,"to_run":2}).json()
        f = next(f for f in report["flows"] if f["from_status"]=="Open" and f["to_status"]=="Closed")
        result = self.client.get(BASE+"/requests",params={"from_run":1,"to_run":2,"flow":f["id"]}).json()
        self.assertEqual(result["matched"],1)
        self.assertEqual(result["items"][0]["request_id"],"A")
        self.assertEqual(result["items"][0]["fields_changed"]["status"],{"before":"Open","after":"Closed"})

    def test_first_observed_has_no_before_state(self):
        data=self.client.get(BASE+"/requests",params={"from_run":1,"to_run":2,"kind":"first_observed"}).json()
        self.assertEqual(data["matched"],2)
        self.assertTrue(all(r["before"] is None for r in data["items"]))

    def test_reverted_updates_are_not_endpoint_status_change(self):
        report=self.client.get(BASE,params={"from_run":1,"to_run":3}).json()
        self.assertEqual(report["counts"]["status_changed"],0)
        self.assertEqual(report["observed_update_events"],3)

    def test_pagination_is_filtered_and_stable(self):
        params={"from_run":1,"to_run":2,"kind":"first_observed","limit":1}
        first=self.client.get(BASE+"/requests",params=params).json()
        second=self.client.get(BASE+"/requests",params={**params,"after":first["next_cursor"]}).json()
        self.assertEqual(first["matched"],2)
        self.assertEqual([first["items"][0]["request_id"],second["items"][0]["request_id"]],["N","Z"])
        self.assertIsNone(second["next_cursor"])

    def test_same_snapshot_valid_and_unchanged(self):
        report=self.client.get(BASE,params={"from_run":1,"to_run":1}).json()
        self.assertEqual(report["counts"]["unchanged"],4)
        self.assertEqual(report["counts"]["first_observed"],0)

    def test_city_isolation_and_read_only(self):
        before=self.path.read_bytes()
        report=self.client.get("/api/v1/cities/chicago/replay",params={"from_run":1,"to_run":1}).json()
        self.assertEqual(report["after_observed"],1)
        self.assertEqual(report["flows"][0]["to_status"],"Completed")
        self.client.get(BASE,params={"from_run":1,"to_run":3})
        self.assertEqual(before,self.path.read_bytes())

    def test_validation(self):
        for url in (
            BASE+"?from_run=2&to_run=1",
            BASE+"/requests?from_run=1&to_run=2&kind=bad",
            BASE+"/requests?from_run=1&to_run=2&limit=25",
            BASE+"/requests?from_run=1&to_run=2&flow=bad",
        ):
            self.assertEqual(self.client.get(url).status_code,422)
        self.assertEqual(self.client.get(BASE+"?from_run=1&to_run=99").status_code,404)


if __name__ == "__main__":
    unittest.main()
