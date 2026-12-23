"""Keep the source IDs needed for incremental collection out of public snapshots."""
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from cryptography.fernet import Fernet

FILES = ('civicreplay.sqlite', 'chicago.sqlite', 'auto-sync.jsonl')


def pack(directory, key):
    buffer = BytesIO()
    with ZipFile(buffer, 'w', ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(directory / name, name)
    return Fernet(key).encrypt(buffer.getvalue())


def unpack(payload, directory, key):
    data = Fernet(key).decrypt(payload)
    with ZipFile(BytesIO(data)) as archive:
        if sorted(archive.namelist()) != sorted(FILES):
            raise ValueError('Unexpected checkpoint contents')
        directory.mkdir(exist_ok=False)
        for name in FILES:
            (directory / name).write_bytes(archive.read(name))


def restore(key):
    Fernet(key)
    runs = json.loads(subprocess.check_output([
        'gh', 'run', 'list', '--workflow', 'refresh.yml', '--branch', 'main',
        '--status', 'success', '--limit', '1', '--json', 'databaseId'
    ]))
    if not runs:
        print('First cloud collection. Starting a separate history from the local demo.')
        return
    subprocess.run(['gh', 'run', 'download', str(runs[0]['databaseId']),
                    '--name', 'sync-state'], check=True)
    unpack(Path('state.bin').read_bytes(), Path('data'), key)


if __name__ == '__main__':
    secret = os.environ['SYNC_KEY'].strip()
    if sys.argv[1:] == ['restore']:
        restore(secret)
    elif sys.argv[1:] == ['save']:
        Path('state.bin').write_bytes(pack(Path('data'), secret))
    else:
        raise SystemExit('Expected restore or save')
