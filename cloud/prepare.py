"""Export a public demo projection or restore it in a fresh container."""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import gzip, json, sqlite3, sys, hashlib
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from civicreplay import assert_source, SCHEMA
from sources import SOURCES
BUNDLE = HERE / 'snapshot.json.gz'
FIELDS = ('service_request_type','department','status','created_date','closed_date','update_date','overall_service_request_due')

def stamp(value):
    return datetime.fromisoformat(value).isoformat()

def grid(key):
    path=ROOT/'dashboard'/'areas'/(key+'.json')
    if not path.exists():
        raise SystemExit(f'Missing {key} area data. Run auto_sync.py run first.')
    data=json.loads(path.read_text(encoding='utf8'))
    cells=[]
    for cell in data['cells']:
        lat,lon = float(cell['lat']),float(cell['lon'])
        if any(abs(x*50-.5-round(x*50-.5))>1e-6 for x in (lat,lon)):
            raise ValueError('Expected a grid center')
        series=[]
        for step in cell['series']:
            n=step.get('total')
            series.append(dict(total=n if n and n>=3 else None,issues={k:int(v) for k,v in step['issues'].items() if int(v)>=3}))
        cells.append(dict(lat=round(lat,2),lon=round(lon,2),label=cell.get('label'),series=series))
    return dict(city=key,checked=int(data['checked']),located=int(data['located']),generated=stamp(data['generated']),
                frames=[dict(run=int(f['run']),time=stamp(f['time'])) for f in data['frames']],cells=cells)

def export():
    result=dict(exported=datetime.now(timezone.utc).isoformat(),cities={},attempts=[])
    for key,source in SOURCES.items():
        uri=source.path(ROOT/'data').resolve().as_uri()+'?mode=ro'
        with closing(sqlite3.connect(uri,uri=True)) as db:
            db.execute('BEGIN')
            assert_source(db,source.url)
            runs=[[rid,stamp(t),f,a,r] for rid,t,f,a,r in db.execute('select run_id,captured_at,fetched,accepted,rejected from runs order by run_id')]
            if not runs:raise SystemExit('No captures for '+key)
            keys={}
            versions=[]
            for rid,req,kind,raw in db.execute('select run_id,request_id,change_type,payload from versions order by version_id'):
                alias=keys.setdefault(req,'DEMO-'+key.upper()+'-'+str(len(keys)+1).zfill(6))
                row=json.loads(raw)
                fields={f:row.get(f) for f in FIELDS}
                versions.append([rid,alias,kind,fields])
            data=grid(key)
            if not data['frames'] or data['frames'][-1]['run']!=runs[-1][0]:
                raise SystemExit('Map and captures differ for '+key+'. Finish a successful auto_sync.py run and retry.')
            result['cities'][key]=dict(runs=runs,versions=versions,grid=data)
            print(key,len(keys),'aliased request IDs,',len(runs),'captures,',len(data['cells']),'map cells')
    for line in (ROOT/'data/auto-sync.jsonl').read_text(encoding='utf8').splitlines():
        if not line.strip():continue
        row=json.loads(line)
        clean={}
        for key in SOURCES:
            step=row['cities'][key]
            if step['stage'] not in ('complete','capture','map'):raise ValueError('Unexpected sync stage')
            clean[key]={'stage':step['stage']}
            if 'run_id' in step:
                clean[key].update(run_id=int(step['run_id']),checkpoint=stamp(step['checkpoint']))
        result['attempts'].append(dict(finished_utc=stamp(row['finished_utc']),cities=clean))
    if not result['attempts']:raise SystemExit('Missing sync history.')
    for key,city in result['cities'].items():
        if result['attempts'][-1]['cities'][key].get('run_id')!=city['runs'][-1][0]:
            raise SystemExit('Run auto_sync.py run successfully before preparing the demo.')
    tmp=BUNDLE.with_suffix('.tmp')
    with gzip.open(tmp,'wt',encoding='utf8') as out:json.dump(result,out,separators=(',',':'),allow_nan=False)
    if tmp.stat().st_size>40_000_000:raise SystemExit('Snapshot is too large. Reduce history before publishing.')
    tmp.replace(BUNDLE)
    print('Ready for review. Snapshot contains city service categories, statuses, departments, dates, map aggregates and capture statistics. No source request IDs or addresses.')

def restore():
    if (ROOT/'data').exists():raise SystemExit('Restore requires a fresh build directory without data/.')
    result=json.loads(gzip.decompress(BUNDLE.read_bytes()))
    directory=ROOT/'data'
    directory.mkdir()
    web=ROOT/'dashboard'
    for key,source in SOURCES.items():
        item=result['cities'][key]
        with closing(sqlite3.connect(source.path(directory))) as db:
            db.executescript(SCHEMA)
            with db:
                for rid,t,f,a,r in item['runs']:
                    db.execute('INSERT INTO runs VALUES (?,?,?,?,?,?)',(rid,t,source.url,f,a,r))
                for rid,alias,kind,fields in item['versions']:
                    fields['service_request_number']=alias
                    raw=json.dumps(fields,sort_keys=True,separators=(',',':'),ensure_ascii=False)
                    db.execute('INSERT INTO versions(request_id,run_id,payload,digest,change_type) VALUES(?,?,?,?,?)',
                               (alias,rid,raw,hashlib.sha256(raw.encode()).hexdigest(),kind))
        (web/'areas'/(key+'.json')).write_text(json.dumps(item['grid']),encoding='utf8')
    (directory/'auto-sync.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in result['attempts']),encoding='utf8')
    for name in ('theme.css','theme.js'):
        (web/'cinema'/name).write_bytes((HERE/name).read_bytes())
    page=web/'index.html'
    html=page.read_text(encoding='utf8')
    if 'cinema/theme.js' not in html:
        html=html.replace('</head>','<link rel="stylesheet" href="cinema/theme.css"><script defer src="cinema/theme.js"></script></head>',1)
    for link,title in [('areas/','Area map'),('insights.html','Insights')]:
        if 'href="'+link+'"' not in html:
            html=html.replace('</nav>','<a class="nav-link" href="'+link+'">'+title+'</a></nav>',1)
    page.write_text(html,encoding='utf8')
    date=stamp(result['exported'])[:10]
    note='<div style="background:#e3eeff;color:#193571;text-align:center;font:600 13px/1.5 system-ui;padding:8px">Portfolio snapshot · '+date+' UTC · Demo IDs replace city request numbers · No live updates</div>'
    for page in (web/'index.html',web/'insights.html',web/'areas/index.html',web/'areas/flat.html'):
        if not page.exists():continue
        html=page.read_text(encoding='utf8')
        if '<body>' in html:html=html.replace('<body>','<body>'+note,1)
        else:html=html.replace('<header>',note+'<header>',1)
        page.write_text(html,encoding='utf8')
    mod=ROOT/'insights.py'
    code=mod.read_text(encoding='utf8').replace('return report(directory,city)',f"return report(directory,city,now=datetime.fromisoformat({stamp(result['exported'])!r}))")
    mod.write_text(code,encoding='utf8')

if __name__=='__main__':
    if sys.argv[1:]==['--restore']:restore()
    elif not sys.argv[1:]:export()
    else:raise SystemExit('Run python cloud/prepare.py')
