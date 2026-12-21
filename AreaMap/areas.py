"""Build aggregate map data next to the existing dashboard. Run from the repo root."""
from pathlib import Path
import sys, json, math, sqlite3, tempfile
from contextlib import closing
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from sources import SOURCES
from incremental import get_rows,literal

BOUNDS={'dallas':(32.50,33.11,-97.10,-96.40),'chicago':(41.62,42.04,-87.96,-87.50)}
OUT=ROOT/'dashboard'/'areas'

def grid(city,row):
    try:
        pair=row['lat_long_location'].strip('() ').split(',') if city=='dallas' else (row['latitude'],row['longitude'])
        lat,lon=map(float,pair)
        south,north,west,east=BOUNDS[city]
        if south<=lat<=north and west<=lon<=east:
            return math.floor(lat*50),math.floor(lon*50)
    except (KeyError,TypeError,ValueError,AttributeError):
        pass
    return None

def summarize(city,ids,fetch=get_rows,frames=None):
    source=SOURCES[city]
    field=source.id_field
    coords='lat_long_location' if city=='dallas' else 'latitude,longitude'
    locations={}
    for i in range(0,len(ids),80):
        group=ids[i:i+80]
        if fetch is get_rows:print(city, "checking", i+1, "to", i+len(group), "of",len(ids),flush=True)
        rows=fetch({'$select':field+','+coords,'$where':field+' in ('+','.join(map(literal,group))+')','$limit':'1000'},source=source)
        for row in rows:
            key=row.get(field)
            if key not in group:continue
            point=grid(city,row)
            if key in locations and locations[key]!=point:point=None
            locations[key]=point
    counts={}
    for cell in locations.values():
        if cell:counts[cell]=counts.get(cell,0)+1
    visible=[dict(lat=(y+.5)/50,lon=(x+.5)/50,count=n) for (y,x),n in counts.items() if n>=3]
    visible.sort(key=lambda x:-x['count'])
    if frames is not None:
        from collections import Counter
        from labels import label_cells
        for cell in visible:
            xy=(round(cell['lat']*50-.5),round(cell['lon']*50-.5))
            members=[key for key,loc in locations.items() if loc==xy]
            cell['series']=[]
            for info,types in frames:
                totals=Counter(types[key] for key in members if key in types)
                n=sum(totals.values())
                cell['series'].append(dict(total=n if n>=3 else None,
                    issues={k:v for k,v in totals.items() if v>=3}))
        try:
            label_cells(city,visible)
        except Exception as error:
            print('Boundary labels unavailable, keeping grid centers:',type(error).__name__)
    return dict(city=city,frames=[meta for meta,_ in frames or []],checked=len(ids),located=sum(counts.values()),cells=visible,
                generated=datetime.now(timezone.utc).isoformat())

def build(city):
    source=SOURCES[city]
    path=source.path(ROOT/'data')
    if not path.is_file():return None
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        from civicreplay import assert_source
        assert_source(db,source.url)
        db.execute("BEGIN")
        ids=[r[0] for r in db.execute('select request_id from versions group by request_id order by max(version_id) desc limit 2000')]
        runs=db.execute('select run_id,captured_at from runs order by run_id desc limit 10').fetchall()[::-1]
        frames=[]
        selected=set(ids)
        types={}
        previous=0
        for run,stamp in runs:
            for key,payload in db.execute("select request_id,payload from versions where run_id>? and run_id<=? order by version_id",(previous,run)):
                if key in selected:types[key]=json.loads(payload).get('service_request_type') or 'Unspecified'
            frames.append((dict(run=run,time=stamp),types.copy()))
            previous=run
    if not ids:return None
    return summarize(city,ids,frames=frames)

def install():
    import shutil
    home=ROOT/'dashboard'/'index.html'
    html=home.read_text(encoding='utf8')
    link='<a class="nav-link" href="areas/">Area map</a>'
    if '</nav>' not in html:raise SystemExit('Expected the original redesigned dashboard with a navigation bar.')
    OUT.mkdir(exist_ok=True)
    for name in ('index.html','flat.html','maplibre-gl.js','maplibre-gl.css','LICENSE.txt','leaflet.js','leaflet.css','LICENSE'):
        shutil.copyfile(Path(__file__).with_name(name),OUT/name)
    if link not in html:home.write_text(html.replace('</nav>',link+'</nav>',1),encoding='utf8')
    for city in SOURCES:
        target=OUT/(city+'.json')
        try:
            report=build(city)
            if not report:
                target.unlink(missing_ok=True)
                print(city,'No local captures yet.');continue
            with tempfile.NamedTemporaryFile(mode='w',dir=OUT,delete=False,encoding='utf8') as f:
                json.dump(report,f)
            Path(f.name).replace(target)
            print(city,report['located'],'located out of',report['checked'],'checked,',len(report['cells']),'visible areas.')
        except Exception as e:
            print(city,'Refresh failed:',type(e).__name__,getattr(e,'code',''),str(getattr(e,'reason',''))[:150],'. Any previous map is retained.')
    print('Open /dashboard/areas/ on your dashboard server.')
if __name__=='__main__':install()
