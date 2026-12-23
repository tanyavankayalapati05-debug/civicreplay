"""Check the public export before it leaves the collector."""
import gzip
import json
import re
from pathlib import Path


def require(condition):
    if not condition:
        raise ValueError('Unexpected public snapshot structure or incomplete capture')


def validate(data):
    require(set(data) == {'cities', 'attempts', 'exported'})
    require(set(data['cities']) == {'dallas', 'chicago'})
    for entry in data['attempts']:
        require(set(entry) == {'finished_utc', 'cities'} and entry['cities'].keys() == data['cities'].keys())
        for step in entry['cities'].values():
            require(set(step) <= {'stage', 'run_id', 'checkpoint'})
    for key, city in data['cities'].items():
        require(set(city) == {'runs', 'versions', 'grid'})
        step = data['attempts'][-1]['cities'][key]
        grid = city['grid']
        require(step['stage'] == 'complete' and city['versions'] and grid['cells'])
        require(step['run_id'] == city['runs'][-1][0] == grid['frames'][-1]['run'])
        require(set(grid) == {'city','checked','located','generated','frames','cells'})
        require(all(set(frame) == {'run','time'} for frame in grid['frames']))
        fields = {'service_request_type', 'department', 'status', 'created_date',
                  'closed_date', 'update_date', 'overall_service_request_due'}
        for _, alias, kind, row in city['versions']:
            require(re.fullmatch('DEMO-' + key.upper() + '-[0-9]{6,}', alias))
            require(kind in ('first_seen', 'updated') and set(row) == fields)
            require(all(x is None or isinstance(x, str) for x in row.values()))
        for cell in grid['cells']:
            require(set(cell) == {'lat','lon','label','series'})
            for axis in ('lat','lon'):
                require(abs(cell[axis]*50 % 1 - .5) < 1e-6)
            for point in cell['series']:
                require(set(point) == {'total','issues'})
                require(point['total'] is None or point['total'] >= 3)
                require(all(v >= 3 for v in point['issues'].values()))


if __name__ == '__main__':
    snapshot = Path(__file__).with_name('snapshot.json.gz')
    with gzip.open(snapshot, 'rt', encoding='utf8') as f:
        validate(json.load(f))
    print('Both public snapshots passed validation.')
