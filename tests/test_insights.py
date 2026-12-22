from contextlib import closing
from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
import json
from fastapi.testclient import TestClient
from civicreplay import connect, capture
from sources import DALLAS
from dashboard import create_dashboard
from insights import report, screen, comparable


def sample(root):
    start=datetime(2026,12,1,tzinfo=timezone.utc)
    with closing(connect(DALLAS.path(root))) as db, (root/'auto-sync.jsonl').open('w') as out:
        for i in range(33):
            t=start+timedelta(hours=i*6)
            rows=[dict(service_request_number=str(i)+'-'+str(j),status='Open') for j in range(25 if i==32 else 3)]
            if i==32:
                rows.append(dict(service_request_number='0-0',status='Closed'))
            capture(db,rows,DALLAS.url,t.isoformat())
            event=dict(stage='complete',run_id=i+1,checkpoint=t.replace(tzinfo=None).isoformat())
            print(json.dumps(dict(finished_utc=t.isoformat(),cities=dict(dallas=event,chicago=dict(stage='capture')))),file=out)
    return t


class InsightTests(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)

    def test_short_history(self):
        self.assertEqual(screen(1000,[1]*6)['state'],'learning')

    def test_stable(self):
        self.assertEqual(screen(11,[3]*8)['state'],'within')

    def test_downward(self):
        self.assertEqual(screen(-20,[2]*7,True)['state'],'lower')
        self.assertEqual(screen(0,[200]*7)['state'],'within')

    def test_missing(self):
        self.assertTrue(report(self.root,'dallas')['warnings'])
        self.assertFalse(list(self.root.iterdir()))

    def test_spike_and_transition(self):
        t=sample(self.root)
        d=report(self.root,'dallas',t)
        self.assertEqual(d['samples'],7)
        self.assertEqual(d['metrics']['first']['state'],'higher')
        self.assertEqual(d['metrics']['net']['value'],24)
        self.assertEqual(d['metrics']['updates']['value'],1)

    def test_stale_and_isolated_failure(self):
        t=sample(self.root)
        self.assertFalse(report(self.root,'dallas',t)['warnings'])
        self.assertIn('Capture failed',str(report(self.root,'chicago',t)['warnings']))
        self.assertIn('8 hours',str(report(self.root,'dallas',t+timedelta(hours=9))['warnings']))

    def test_gap(self):
        t=datetime.now(timezone.utc)
        self.assertFalse(comparable([(t,{'run_id':1}),(t,{'run_id':2})],{1:t-timedelta(hours=11),2:t}))

    def test_route(self):
        sample(self.root)
        with TestClient(create_dashboard(self.root)) as client:
            prefix='/api/v1/cities/'
            self.assertEqual(client.get(prefix+'dallas/insights').json()['run'],33)
            self.assertEqual(client.get(prefix+'other/insights').status_code,404)
            (self.root/'auto-sync.jsonl').write_text('bad json')
            self.assertEqual(client.get(prefix+'dallas/insights').status_code,503)
