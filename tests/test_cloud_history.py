from contextlib import closing
import gzip
import json
from pathlib import Path
import tempfile
import unittest

from civicreplay import connect, capture
from cloud.validate import validate
from insights import counts
from sources import DALLAS


class HistoryTests(unittest.TestCase):
    def test_multiple_transitions_and_unknown_status(self):
        with tempfile.TemporaryDirectory() as folder, closing(connect(Path(folder)/'test.sqlite')) as db:
            for i, status in enumerate(['New','Closed','In Progress','Unknown','Closed'], 1):
                capture(db, [{'service_request_number':'A','status':status}], DALLAS.url,
                        f'2026-12-0{i}T00:00:00+00:00')
            rows = counts(db, {2,3,4,5})
            self.assertEqual(rows[2]['to_closed'], 1)
            self.assertEqual(rows[3]['to_open'], 1)
            self.assertEqual(rows[5]['to_closed'], 0)

    def test_public_export_fields(self):
        with gzip.open(Path(__file__).resolve().parents[1]/'cloud/snapshot.json.gz','rt') as f:
            data = json.load(f)
        validate(data)
        data['cities']['dallas']['versions'][0][3]['address'] = 'test'
        with self.assertRaises(ValueError):
            validate(data)
