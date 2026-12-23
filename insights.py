"""Read-only screening of comparable, logged CivicReplay capture intervals."""
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import sqlite3
from statistics import median

from fastapi import HTTPException
from civicreplay import assert_source
from sources import SOURCES

MINIMUM = 7
FIELDS = ('first', 'net', 'updates')


def screen(value, prior, two_sided=False):
    result = dict(value=value, baseline=None, threshold=None, state='learning')
    if len(prior) < MINIMUM:
        return result
    center = median(prior)
    mad = median(abs(n-center) for n in prior)
    margin = max(10, abs(center)*.25, 3.5*1.4826*mad)
    distance = value-center
    flag = abs(distance) > margin if two_sided else distance > margin
    result.update(baseline=center, threshold=round(margin,2),
                  state=('higher' if distance > 0 else 'lower') if flag else 'within')
    return result


def parse_log(path, city):
    if not path.exists():
        return []
    events = []
    with path.open(encoding='utf8') as file:
        for line in file:
            if not line.strip():
                continue
            entry = json.loads(line)
            step = entry['cities'][city]
            stamp = datetime.fromisoformat(entry['finished_utc'])
            if stamp.tzinfo is None or step['stage'] not in ('complete','capture','map'):
                raise ValueError('Invalid sync log')
            events.append((stamp,step))
    return events


def comparable(events, times):
    pairs = []
    for (_,prev),(finished,cur) in zip(events,events[1:]):
        a,b = prev.get('run_id'),cur.get('run_id')
        if a not in times or b not in times or b != a+1:
            continue
        if abs((finished-times[b]).total_seconds()) > 3600:
            continue
        elapsed = (times[b]-times[a]).total_seconds()/3600
        if not 5 <= elapsed <= 7:
            continue
        progress = (datetime.fromisoformat(cur['checkpoint']) -
                    datetime.fromisoformat(prev['checkpoint'])).total_seconds()/3600
        if 4 <= progress <= 8:
            pairs.append(b)
    return pairs


def open_state(payload):
    status = (json.loads(payload).get('status') or '').split('(')[0].strip().lower()
    if status in {'open','new','in progress'}:
        return 1
    if status in {'closed','completed','cancelled','canceled'}:
        return 0
    return None


def counts(db, selected):
    stats = {rid:Counter() for rid in selected}
    last = {}
    for rid,key,payload,kind in db.execute(
            'SELECT run_id,request_id,payload,change_type FROM versions ORDER BY version_id'):
        value = open_state(payload)
        if rid in stats:
            c = stats[rid]
            c['first' if kind=='first_seen' else 'updates'] += 1
            old = last.get(key,0)
            if value is None or old is None:
                c['unknown'] += 1
            else:
                c['net'] += value-old
            if key in last and old is not None and value is not None and value != old:
                c['to_open' if value else 'to_closed'] += 1
        last[key] = value
    return stats


def report(directory, city, now=None):
    now = now or datetime.now(timezone.utc)
    source = SOURCES[city]
    events = parse_log(directory/'auto-sync.jsonl',city)
    result = dict(city=source.label, last=None, stage=None, warnings=[], metrics={},
                  recent=[], samples=0, required=MINIMUM, run=None, eligible=False)
    warnings = result['warnings']
    if not events:
        warnings.append('No sync log yet. Run auto_sync.py run to start the history.')
        return result
    stamp,step = events[-1]
    result.update(last=stamp.isoformat(),stage=step['stage'])
    if now-stamp > timedelta(hours=8):
        warnings.append('No sync attempt logged in over 8 hours. Check the collection schedule and the last successful run.')
    if step['stage'] == 'capture':
        warnings.append('Capture failed. Check the connection and sync log.')
    elif step['stage'] == 'map':
        warnings.append('Capture saved. Map refresh failed, so the map may be older.')
    path = source.path(directory)
    if not path.exists():
        warnings.append('City database missing.')
        return result
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('BEGIN')
        assert_source(db,source.url)
        times = {r:datetime.fromisoformat(t) for r,t in db.execute('SELECT run_id,captured_at FROM runs')}
        if not times:
            warnings.append('No saved captures.')
            return result
        latest = max(times)
        result['run'] = latest
        pairs = comparable(events,times)
        if step.get('run_id') != latest:
            if step['stage'] != 'capture':
                warnings.append('Latest capture does not match the sync log. Waiting for a logged run.')
            return result
        end = times[latest]
        prior = [r for r in pairs if r<latest and timedelta(0)<end-times[r]<=timedelta(days=28)
                 and abs(((end-times[r]).total_seconds()+43200)%86400-43200)<=3600]
        result.update(samples=len(prior),eligible=latest in pairs)
        recent = sorted(times)[-112:]
        stats = counts(db,set(prior+recent))
    result['timeline'] = [
        dict(run=r, time=times[r].isoformat(), first=stats[r]['first'],
             updates=stats[r]['updates'], to_open=stats[r]['to_open'],
             to_closed=stats[r]['to_closed'], eligible=r in pairs)
        for r in recent
    ]
    for r in reversed(recent[-8:]):
        result['recent'].append(dict(run=r,time=times[r].isoformat(),first=stats[r]['first'],
                                     updates=stats[r]['updates'],eligible=r in pairs))
    for field in FIELDS:
        values = [stats[r][field] for r in prior if field!='net' or not stats[r]['unknown']]
        current = stats[latest][field]
        if field=='net' and stats[latest]['unknown']:
            metric = dict(state='unknown',value=None,baseline=None,threshold=None)
        elif not result['eligible']:
            metric = dict(state='unmatched',value=current,baseline=None,threshold=None)
        else:
            metric = screen(current,values,field=='net')
        metric['samples']=len(values)
        result['metrics'][field]=metric
    return result


def attach(app, data_dir=None):
    directory = Path(data_dir) if data_dir is not None else Path(__file__).resolve().parent/'data'

    @app.get('/api/v1/cities/{city}/insights',tags=['Insights'])
    def city_insights(city: str):
        if city not in SOURCES:
            raise HTTPException(404,'Unknown city')
        try:
            return report(directory,city)
        except (ValueError,TypeError,KeyError,AttributeError,sqlite3.Error,OSError):
            raise HTTPException(503,'Cannot verify the saved data or sync log. Check the local files.') from None
