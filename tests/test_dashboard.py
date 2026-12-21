"""Offline checks for dashboard delivery and API integration."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient

from civicreplay import capture, connect
from dashboard import create_dashboard
from sources import DALLAS


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.client = TestClient(create_dashboard(self.directory))
        self.addCleanup(self.client.close)

    def test_dashboard_html_served_with_assets(self):
        response = self.client.get("/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("CivicReplay", response.text)
        self.assertIn('href="styles.css"', response.text)
        self.assertIn('src="app.js"', response.text)
        for path in ("/dashboard/styles.css", "/dashboard/app.js"):
            self.assertEqual(self.client.get(path).status_code, 200)

    def test_city_photographs_are_bundled(self):
        for name in ("dallas.jpg", "chicago.jpg", "dallas-hero.jpg", "chicago-hero.jpg"):
            response = self.client.get("/dashboard/images/" + name)
            self.assertEqual(response.status_code, 200)
            self.assertIn("image/jpeg", response.headers["content-type"])
            self.assertTrue(response.content.startswith(b"\xff\xd8"))
        credits = self.client.get("/dashboard/images/ATTRIBUTION.md").text
        self.assertIn("Tony Webster", credits)
        self.assertIn("Chris Rycroft", credits)
        self.assertIn("Carol M. Highsmith", credits)
        self.assertIn("Akshat S. Chaturvedi", credits)

    def test_root_opens_dashboard_directly(self):
        response = self.client.get("/", follow_redirects=False)
        self.assertEqual(response.status_code, 307)
        self.assertEqual(response.headers["location"], "/dashboard/")
        self.assertIn("Dallas in focus", self.client.get("/").text)

    def test_dashboard_redirect(self):
        response = self.client.get("/dashboard", follow_redirects=False)
        self.assertEqual(response.status_code, 307)
        self.assertTrue(response.headers["location"].endswith("/dashboard/"))

    def test_api_and_dashboard_share_origin(self):
        with closing(connect(DALLAS.path(self.directory))) as db:
            capture(db, [{"service_request_number":"EXAMPLE", "status":"Open"}], DALLAS.url)
        response = self.client.get("/api/v1/cities/dallas/requests")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["items"][0]["record"]["service_request_number"], "EXAMPLE")
        self.assertEqual(self.client.get("/docs").status_code, 200)

    def test_missing_db_not_created_on_dashboard_load(self):
        self.client.get("/dashboard/")
        self.client.get("/api/v1/cities")
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_dashboard_assets_do_not_expose_parent_files(self):
        self.assertEqual(self.client.get("/dashboard/%2e%2e/civicreplay.py").status_code, 404)
        self.assertEqual(self.client.get("/dashboard/data/civicreplay.sqlite").status_code, 404)


if __name__ == "__main__":
    unittest.main()
