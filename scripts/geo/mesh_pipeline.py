"""Run one resumable facade survey outside the game. No network without --fetch.

All outputs stay on the data volume. A successful run stages a candidate for
review, never changes src/map or Git. See mesh-resume.md for the prerequisites.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from facade_common import WORK, ROOT

SCRIPTS = ROOT / 'scripts/geo'
MESH = Path(os.environ.get('LYON_MESH', WORK.parent / 'mesh-2023')).resolve()
VISION = Path(os.environ.get('LYON_VISION', WORK.parent / 'vision')).resolve()
JOBS = MESH / 'worker'
WEIGHTS = SCRIPTS / 'labels/lyon.safetensors'
RESERVE = 13_000_000_000


@contextmanager
def exclusive(path, probe=False):
    # An OS lock, released even after a crash. Never infer ownership from
    # yesterday's PID or remove a file that another worker might be using.
    with path.open('rb' if probe else 'a+b') as handle:
        if not probe and not handle.tell():
            handle.write(b'0')
            handle.flush()
        handle.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBRLCK if probe else msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, (fcntl.LOCK_SH if probe else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        except OSError as exc:
            raise SystemExit('Another facade worker owns this cache.') from exc
        yield


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def save(path, record):
    partial = path.with_suffix('.tmp')
    partial.write_text(json.dumps(record, indent=2), encoding='utf8')
    partial.replace(path)


CENTRE = ('69381','69385','69382','69386')
LYON = (*(str(69380+i) for i in range(1,10)), '69266')


def steps(mode, device, destination, whole_city=False):
    scan = ['mesh_stream.py', '--districts', *(LYON if whole_city else CENTRE),
            '--heritage', '--min-extent', '.65', '--municipal', '--include-local']
    if mode == 'plan':
        yield 'plan', scan
        return
    detect = ['facade_vision.py', '--mesh', '--mirror', '--resume',
              '--weights', str(WEIGHTS), '--device', device]
    # Check runtime dependencies before downloading. Catch up with existing
    # observations immediately, then rerun only changed frames at the end.
    if mode in ('detect', 'fetch'):
        yield 'existing', detect
        yield 'existing-municipal', detect + ['--regional']
        if mode == 'detect':
            return
        yield 'acquire', scan + [
            '--fetch', '--requests', '110000' if whole_city else '55000',
            '--megabytes', '70000' if whole_city else '32200',
            '--output-mb', '8000' if whole_city else '6500',
            '--archive-mb', '14000' if whole_city else '10000',
            '--memory-mb', '1200', '--interval', '.25', '--reserve-gb', '13',
            '--progress-file', str(destination / 'acquisition.json'),
            '--pause-file', str(destination / 'pause.flag')]
    yield 'masks', ['mesh_review.py']
    yield 'municipal', ['mesh_municipal.py', '--verify']
    yield 'coverage', ['mesh_coverage.py', '--current', '--heritage']
    yield 'depth', ['mesh_recess.py', '--depth-tiles']
    yield 'depth-municipal', ['mesh_recess.py', '--municipal']
    yield 'detect', detect
    yield 'detect-municipal', detect + ['--regional']
    yield 'compile', ['facade_compile.py', '--jobs', '3', '--mirror', '--regional',
                      '--resume', '--weights', str(WEIGHTS),
                      '--output', str(destination / 'apertures.js')]


def run(mode, device, jobs=JOBS, whole_city=False):
    jobs.mkdir(exist_ok=True, parents=True)
    with exclusive(jobs / 'worker.lock'):
        directory = jobs / str(time.time_ns())
        directory.mkdir()
        state = dict(pid=os.getpid(), mode=mode, device=device, started=timestamp(),
                     directory=str(directory), completed=[], result='running',
                     area='lyon-villeurbanne' if whole_city else 'centre')
        log = directory / 'run.log'
        env = os.environ.copy()
        env.update(TEMP=str(directory), TMP=str(directory), TMPDIR=str(directory),
                   OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
                   LYON_OBSERVATIONS=str(VISION / 'paired'),
                   PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
        env['PYTHONPATH'] = os.pathsep.join([str(ROOT / '.geo/lib'),
                                            str(WORK.parent / 'ortho/lib')])

        def update(**fields):
            state.update(fields, updated=timestamp())
            save(directory / 'state.json', state)
            save(jobs / 'latest.json', state)

        print(directory, flush=True)
        try:
            update(step='preflight')
            if mode != 'plan':
                for p in (WEIGHTS, VISION / 'paired/proposals-18',
                          VISION / 'paired/proposals-18-regional', ROOT / '.geo/terrain-shared.npy'):
                    if not p.exists():
                        raise FileNotFoundError(p)
            with log.open('ab', buffering=0) as out:
                for step, args in steps(mode, device, directory, whole_city):
                    if (directory / 'pause.flag').exists():
                        update(result='paused')
                        return
                    if mode != 'plan' and shutil.disk_usage(directory).free < RESERVE:
                        raise RuntimeError('Not enough spare space on the survey volume')
                    update(step=step)
                    out.write(f'\n{timestamp()} {step}\n'.encode())
                    cmd = [sys.executable, '-B', '-u', str(SCRIPTS / args[0]), *args[1:]]
                    subprocess.run(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                   stdout=out, stderr=subprocess.STDOUT, check=True)
                    if step == 'acquire' and (directory / 'pause.flag').exists():
                        update(result='paused')
                        return
                    state['completed'].append(step)
            update(result='ready' if mode in ('fetch','finish') else 'done')
        except BaseException as exc:
            update(result='error', error=str(exc))
            raise
        finally:
            print(json.dumps(state), flush=True)


def inspect_worker(pause=False, jobs=JOBS):
    record = jobs / 'latest.json'
    if not record.is_file():
        print('No survey started.')
        return
    state = json.loads(record.read_text(encoding='utf8'))
    folder = Path(state['directory'])
    if folder.resolve().parent != jobs.resolve() or not folder.name.isdigit():
        raise ValueError('Invalid survey directory')
    if state['result'] == 'running':
        try:
            with exclusive(jobs / 'worker.lock', probe=True):
                state['result'] = 'interrupted'
        except SystemExit:
            if pause:
                (folder / 'pause.flag').touch()
                print('Pause requested.')
    progress = folder / 'acquisition.json'
    if progress.is_file():
        state['acquisition'] = json.loads(progress.read_text(encoding='utf8'))
    print(json.dumps(state, indent=2))
    if (folder / 'run.log').exists():
        with (folder / 'run.log').open('rb') as log:
            log.seek(max(0, log.seek(0, 2)-4096))
            for line in log.read().decode('utf8', errors='replace').splitlines()[-4:]:
                print(line[:280])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    task = parser.add_mutually_exclusive_group()
    for name in ('plan', 'fetch', 'finish', 'detect', 'status', 'pause'):
        task.add_argument('--'+name, dest='mode', action='store_const', const=name)
    parser.add_argument('--device', choices=('auto','cuda','cpu'), default='auto')
    parser.add_argument('--whole-city', action='store_true',
                        help='All nine Lyon districts and Villeurbanne, plus heritage buffers')
    args = parser.parse_args()
    if args.mode in ('status','pause'):
        inspect_worker(args.mode == 'pause')
    else:
        run(args.mode or 'plan', args.device, whole_city=args.whole_city)
