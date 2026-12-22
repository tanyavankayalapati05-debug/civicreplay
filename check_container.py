"""Verify the CivicReplay HTTP service and explicitly report missing city data."""
import argparse
import json
from urllib.request import urlopen

def check(port, require_data=False):
    base = f'http://127.0.0.1:{port}'
    def get(path):
        with urlopen(base + path, timeout=30) as response:
            return response.read()
    def api(path):
        return json.loads(get('/api/v1/' + path))
    if api('health').get('status') != 'ok':
        raise RuntimeError('Health check failed')
    for path in ('/', '/dashboard/insights.html', '/dashboard/areas/'):
        if b'CivicReplay' not in get(path):
            raise RuntimeError('Unexpected response from ' + path)
        print('Page OK', path)
    cities = {c['source']: c for c in api('cities')['cities']}
    missing = []
    for key in ('dallas','chicago'):
        city = cities[key]
        if city['state'] == 'error':
            raise RuntimeError('Cannot read ' + key + ' database')
        print(key, city['state'], city.get('distinct_requests',0), 'distinct requests')
        if city['state'] != 'collected':
            missing.append(key)
        if api(f'cities/{key}/insights')['city'].lower() != key:
            raise RuntimeError('Insights mismatch for ' + key)
    if require_data and missing:
        raise RuntimeError('Check the data mount and captures for ' + ', '.join(missing))
    print('CivicReplay smoke checks passed.')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8002)
    parser.add_argument('--require-data',action='store_true')
    args=parser.parse_args()
    check(args.port,args.require_data)
