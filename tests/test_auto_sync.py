import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import auto_sync as job


class AutoTests(unittest.TestCase):
    def test_failure_isolated(self):
        def capture(city):
            if city == 'dallas':
                raise TimeoutError()
            return {'accepted': 10}
        result = job.cycle(capture, lambda city: 3)
        self.assertEqual(result['dallas']['stage'], 'capture')
        self.assertEqual(result['chicago']['stage'], 'complete')

    def test_map_failure_preserves_capture(self):
        def fail(city):
            raise ValueError('empty')
        result = job.cycle(lambda c: {'run_id': 7}, fail)
        self.assertEqual(result['chicago']['run_id'], 7)
        self.assertEqual(result['chicago']['stage'], 'map')

    def test_bad_json_preserves_prior_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'map.json'
            job.publish(target, {'count': 3})
            with self.assertRaises(ValueError):
                job.publish(target, {'count':float('nan')})
            self.assertEqual(json.loads(target.read_text()), {'count':3})
            self.assertEqual(list(target.parent.iterdir()), [target])

    def test_overlap_and_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'lock'
            with job.exclusive(path):
                with self.assertRaises(RuntimeError):
                    with job.exclusive(path):
                        self.fail('Overlap')
            with job.exclusive(path):
                pass

    def test_two_city_repeat(self):
        import incremental
        def api(params, *, source):
            return [{source.id_field:'A', source.update_field:'2026-12-01T09:00:00'}]
        with tempfile.TemporaryDirectory() as tmp, patch.object(job,'DATA',Path(tmp)), patch.object(incremental,'get_rows',api):
            for expected in (1,0):
                result = job.cycle(job.capture_city,lambda c: 4)
                for item in result.values():
                    self.assertEqual(item['stage'],'complete',item)
                    self.assertEqual(item['first_seen'],expected)

    def test_empty_map_keeps_previous(self):
        if not (job.ROOT/'AreaMap'/'areas.py').exists():
            self.skipTest('AreaMap not installed')
        with patch('areas.build',return_value={'located':0}), patch.object(job,'publish') as write:
            with self.assertRaises(ValueError):
                job.refresh('dallas')
            write.assert_not_called()
