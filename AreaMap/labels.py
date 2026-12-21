"""Label grid centers using public boundary polygons. No request coordinates sent."""
from urllib.request import urlopen
import json

LAYERS = {
 'dallas': ('https://services2.arcgis.com/rwnOSbfKSwyTBcwN/arcgis/rest/services/NeighborhoodAssociations/FeatureServer/0/query?where=1%3D1&outFields=ASSO_NAME&outSR=4326&geometryPrecision=5&f=geojson','ASSO_NAME'),
 'chicago': ('https://data.cityofchicago.org/resource/igwz-8jzy.geojson?$limit=100','community')
}

def contains(ring,x,y):
    inside=False
    a,b=ring[-1][:2]
    for point in ring:
        c,d=point[:2]
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a:
            inside=not inside
        a,b=c,d
    return inside

def polygons(data,field):
    for f in data['features']:
        geo=f.get('geometry') or {}
        label=(f['properties'].get(field) or '').strip()
        if not label or geo.get('type') not in ('Polygon','MultiPolygon'):continue
        parts=geo['coordinates']
        if geo['type']=='Polygon':parts=[parts]
        for rings in parts:
            if not rings or not rings[0]:continue
            xs,ys=tuple(zip(*rings[0]))[:2]
            yield (min(xs),min(ys),max(xs),max(ys)),rings,label.title() if label.isupper() else label

def label_cells(city,cells):
    url,key=LAYERS[city]
    with urlopen(url,timeout=35) as response: data=json.load(response)
    areas=list(polygons(data,key))
    for cell in cells:
        x,y=cell['lon'],cell['lat']
        names=set()
        for (l,b,r,t),rings,name in areas:
            if l<=x<=r and b<=y<=t and contains(rings[0],x,y) and not any(contains(h,x,y) for h in rings[1:] if h):
                names.add(name)
        if names:cell['label']=' / '.join(sorted(names))
