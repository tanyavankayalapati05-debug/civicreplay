"""Scheduled local capture and area history refresh for CivicReplay."""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
TASK = 'CivicReplay-311'
sys.path.insert(0, str(ROOT / 'AreaMap'))


@contextmanager
def exclusive(path):
    with path.open('a+b') as handle:
        if not handle.tell():
            handle.write(b'0')
            handle.flush()
        handle.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError('Cannot lock sync file. Check for another running sync.') from error
        yield  # Closing the handle releases the OS lock, including on process exit.


def publish(path, report):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode='w', encoding='utf8') as out:
        tmp = Path(out.name)
        try:
            json.dump(report, out, allow_nan=False)
            out.close()
            tmp.replace(path)
        finally:
            out.close()
            tmp.unlink(missing_ok=True)


def capture_city(city):
    from sources import SOURCES
    from civicreplay import connect
    from incremental import sync
    source = SOURCES[city]
    with closing(connect(source.path(DATA))) as db:
        result = sync(db, source=source, max_pages=60, page_size=500)
    return {k: result[k] for k in ('run_id', 'accepted', 'updated', 'first_seen', 'checkpoint')}


def refresh(city):
    from areas import build
    report = build(city)
    if not report or not report.get('located') or not report.get('frames'):
        raise ValueError('No usable map data. Previous map retained.')
    publish(ROOT / 'dashboard' / 'areas' / (city+'.json'), report)
    return len(report['cells'])


def cycle(capture=capture_city, rebuild=refresh):
    results = {}
    for city in ('dallas','chicago'):
        item = results[city] = {'stage':'capture'}
        try:
            item.update(capture(city))
            item['stage'] = 'map'
            item['visible_squares'] = rebuild(city)
            item['stage'] = 'complete'
        except Exception as exc:
            item['error'] = type(exc).__name__
            if isinstance(exc, ValueError):
                item['detail'] = str(exc)[:160]
            if hasattr(exc,'code'):
                item['http'] = exc.code
            if hasattr(exc,'reason'):
                item['reason'] = type(exc.reason).__name__
    return results


REGISTER = r"""
$ErrorActionPreference = 'Stop'
$name = 'CivicReplay-311'
$action = New-ScheduledTaskAction -Execute $env:CR_PY -Argument 'auto_sync.py run' -WorkingDirectory $env:CR_ROOT
$times = foreach ($hour in 0,6,12,18) {
    New-ScheduledTaskTrigger -Daily -At ([datetime]::Today.AddHours($hour))
}
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 45) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $times -Settings $settings -Principal $principal -Description 'Update Dallas and Chicago 311 captures and area history.' | Out-Null
Get-ScheduledTaskInfo -TaskName $name | Select-Object TaskName,NextRunTime | Format-List
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['run','enable','status','disable'])
    cmd = parser.parse_args().command
    os.chdir(ROOT)
    log = DATA / 'auto-sync.jsonl'
    if cmd == 'status':
        if log.exists():
            print(json.dumps(json.loads(log.read_text(encoding='utf8').splitlines()[-1]), indent=2))
        else:
            print('No completed automatic sync yet.')
        if os.name == 'nt':
            return subprocess.call(['schtasks.exe','/Query','/TN',TASK])
        return 0
    if cmd == 'disable':
        if os.name != 'nt':
            parser.error('Windows required')
        return subprocess.call(['schtasks.exe','/Change','/TN',TASK,'/DISABLE'])
    if not (ROOT/'AreaMap'/'areas.py').is_file() or not (ROOT/'dashboard'/'areas'/'index.html').is_file():
        parser.error('Install the Area Replay map first.')
    import areas, incremental, sources
    if cmd == 'enable':
        if os.name != 'nt':
            parser.error('Windows required')
        python = Path(sys.executable).with_name('pythonw.exe')
        if not python.is_file():
            parser.error('Use the Windows virtual environment with pythonw.exe.')
        return subprocess.call(['powershell.exe','-NoProfile','-NonInteractive','-Command',REGISTER],
                               env=dict(os.environ, CR_PY=str(python), CR_ROOT=str(ROOT)))
    if os.name == 'nt':
        try:
            import truststore
        except ImportError:
            pass
        else:
            truststore.inject_into_ssl()
    DATA.mkdir(exist_ok=True)
    with exclusive(DATA/'auto-sync.lock'):
        result = cycle()
        report = {'finished_utc':datetime.now(timezone.utc).isoformat(),'cities':result}
        with log.open('a',encoding='utf8') as out:
            out.write(json.dumps(report)+'\n')
        print(json.dumps(report,indent=2))
        return int(any(r['stage']!='complete' for r in result.values()))


if __name__ == '__main__':
    sys.exit(main())
