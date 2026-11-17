"""Restore exact pinned inputs on Pod B; no dependency resolution or GPU use."""
import concurrent.futures
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path('/workspace/ripple-opt/bootstrap-pod-b')
ENV = Path('/workspace/ripple-opt/venvs/vllm-offline-check-001')
STATE = ROOT / 'state.json'


def run(name, argv, env=None):
    with (ROOT / (name + '.log')).open('xb') as log:
        result = subprocess.run(argv, stdout=log, stderr=subprocess.STDOUT, env=env)
    return {'name': name, 'argv': argv, 'returncode': result.returncode}


def environment():
    env = {**os.environ, 'UV_CACHE_DIR': '/workspace/ripple-opt/uv-cache',
           'UV_PYTHON_DOWNLOADS': 'never', 'PYTHONNOUSERSITE': '1'}
    result = run('environment', [sys.executable, str(ROOT / 'rebuild_environment.py'),
                '--lock', str(ROOT / 'requirements.lock'), '--environment', str(ENV)], env)
    if result['returncode']:
        return result
    check = run('dependency-check', ['uv', 'pip', 'check', '--python', str(ENV / 'bin/python')], env)
    if check['returncode']:
        return check
    return run('metadata-check', [str(ENV / 'bin/python'), '-I', '-B',
               str(ROOT / 'verify_environment_v001.py'), '--provenance', str(ROOT / 'provenance.json'),
               '--provenance-sha256', '0006483c744fb648bb2a43cca11d9c943d160733516ff9fe4463673b1b7df071',
               '--expected-prefix', str(ENV), '--expected-count', '199',
               '--output', str(ROOT / 'environment-check.json')], env)


def main():
    if STATE.exists() or ENV.exists():
        raise RuntimeError('Refusing existing bootstrap/environment; inspect preserved state')
    models = json.loads((ROOT / 'models.lock.json').read_text())
    state = {'pod_id': '3r67e0gprvh2ct', 'pid': os.getpid(), 'phase': 'restoring',
             'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
             'inputs_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in ROOT.iterdir() if p.is_file()}, 'completed': []}
    def save():
        temp = STATE.with_suffix('.tmp')
        temp.write_text(json.dumps(state, indent=2) + '\n')
        temp.replace(STATE)
    save()
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(environment)]
        for index in range(4):
            shard = [{**m, 'files': m['files'][index::4]} for m in models]
            manifest = ROOT / ('models-part-%d.json' % index)
            manifest.write_text(json.dumps(shard, indent=2) + '\n')
            futures.append(executor.submit(run, 'models-%d' % index,
                           [sys.executable, str(ROOT / 'restore_models.py'),
                            '--manifest', str(manifest), '--models-root', '/workspace/models']))
        for future in concurrent.futures.as_completed(futures):
            try:
                state['completed'].append(future.result())
            except Exception as error:
                state['completed'].append({'returncode': -1, 'error': repr(error)})
            save()
    state['phase'] = 'complete' if all(r['returncode'] == 0 for r in state['completed']) else 'failed'
    state['finished_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    save()
    print(json.dumps(state), flush=True)
    return 0 if state['phase'] == 'complete' else 1


if __name__ == '__main__':
    raise SystemExit(main())
