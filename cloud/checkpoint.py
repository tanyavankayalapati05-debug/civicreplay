"""Keep the source IDs needed for incremental collection out of public snapshots."""
from io import BytesIO
import json
import re
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from cryptography.fernet import Fernet

FILES = ('civicreplay.sqlite', 'chicago.sqlite', 'auto-sync.jsonl')


def read_key(value):
    """Accept the padded or unpadded encoding of the same 32-byte key."""
    key = value.strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}=?', key):
        raise SystemExit('Invalid CIVIC_SYNC_KEY. Follow cloud/DEPLOY.md and update the repository secret.')
    key = key.rstrip('=') + '='
    Fernet(key)
    return key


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
    secret = read_key(os.environ['SYNC_KEY'])
    if sys.argv[1:] == ['restore']:
        restore(secret)
    elif sys.argv[1:] == ['save']:
        Path('state.bin').write_bytes(pack(Path('data'), secret))
    else:
        raise SystemExit('Expected restore or save')
