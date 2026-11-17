"""Rehearse an exact local-wheel restore in a new venv and initially absent cache.

Uses uv's offline/no-index mode. Does not claim OS network namespace isolation.
Never modifies or removes an existing environment/cache. No model or GPU imports.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys


def sha(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--archive', type=Path, required=True)
p.add_argument('--environment', type=Path, required=True)
p.add_argument('--cache', type=Path, required=True)
p.add_argument('--python', default='/usr/bin/python3.12')
a = p.parse_args()
if platform.system() != 'Linux' or platform.machine() != 'x86_64':
    p.error('Use the recorded Linux x86_64 container environment')
workspace = Path('/workspace').resolve(strict=True)
archive = a.archive.resolve(strict=True)
if not archive.is_relative_to(workspace):
    p.error('Archive must be inside /workspace')
fresh = []
for path in (a.environment, a.cache):
    if not path.is_absolute() or path.exists() or path.is_symlink():
        p.error('Refusing existing/nonabsolute/symlink path: ' + str(path))
    resolved = path.resolve()
    if resolved == workspace or not resolved.is_relative_to(workspace):
        p.error('Fresh paths must stay inside /workspace')
    fresh.append(resolved)
for left, right in ((fresh[0], fresh[1]), (fresh[0], archive), (fresh[1], archive)):
    if left.is_relative_to(right) or right.is_relative_to(left):
        p.error('Environment/cache/archive paths must not overlap')
environment, cache = fresh
manifest = archive / 'archived-v003.json'
lock = archive / 'offline.requirements.lock'
provenance = archive / 'provenance.json'
verifier = archive / 'verify_environment_v001.py'
for path in (manifest, lock, provenance, verifier):
    if not path.is_file():
        p.error('Missing verified archive input: ' + str(path))
record = json.loads(manifest.read_text())
if not record.get('archive_complete') or len(record.get('archived_wheels', [])) != 199:
    p.error('All 199 wheels must have passed archive verification first')
expected_provenance = '0006483c744fb648bb2a43cca11d9c943d160733516ff9fe4463673b1b7df071'
if sha(provenance) != expected_provenance:
    p.error('Original provenance hash does not match')
uv_found = shutil.which('uv')
if not uv_found:
    p.error('Pinned uv bootstrap is missing')
uv = Path(uv_found).resolve(strict=True)
version = subprocess.check_output([str(uv), '--version'], text=True).strip()
if version.split()[:2] != ['uv', '0.13.4']:
    p.error('Expected uv 0.13.4, got ' + version)
output = archive / 'offline-restore-001'
output.mkdir(exist_ok=False)
bootstrap = output / 'bootstrap'
bootstrap.mkdir()
shutil.copy2(uv, bootstrap / 'uv')
if sha(uv) != sha(bootstrap / 'uv'):
    raise RuntimeError('Bootstrap copy hash mismatch')
report = {
    'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'initially_absent_paths': {'environment': str(environment), 'cache': str(cache)},
    'uv_version': version, 'uv_binary_sha256': sha(uv), 'uv_source_path': str(uv),
    'script_sha256': sha(Path(__file__)),
    'input_sha256': {path.name: sha(path) for path in (manifest, lock, provenance, verifier)},
    'network_controls': {'UV_OFFLINE': '1', 'UV_PYTHON_DOWNLOADS': 'never',
                         'no_index': True, 'os_network_namespace_isolation': False},
    'scope': 'Package restore and metadata check only. Cold GPU serving remains a separate validation.',
    'commands': [], 'passed': False,
}
env = {**os.environ, 'UV_OFFLINE': '1', 'UV_PYTHON_DOWNLOADS': 'never',
       'UV_CACHE_DIR': str(cache), 'PYTHONNOUSERSITE': '1'}


def save():
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')


def run(name, command):
    entry = {'name': name, 'argv': command}
    report['commands'].append(entry)
    save()
    with (output / (name + '.log')).open('xb') as log:
        result = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT)
    entry['exit_code'] = result.returncode
    save()
    if result.returncode:
        raise RuntimeError(name + ' failed; see preserved log')


save()
run('create-venv', [str(uv), 'venv', '--python', a.python, str(environment)])
python = str(environment / 'bin/python')
run('sync', [str(uv), 'pip', 'sync', '--python', python, '--offline', '--no-index',
             '--find-links', str(archive / 'wheels'), '--require-hashes', str(lock)])
run('dependency-check', [str(uv), 'pip', 'check', '--python', python])
run('metadata-check', [python, '-I', '-B', str(verifier), '--provenance', str(provenance),
                       '--provenance-sha256', expected_provenance,
                       '--expected-prefix', str(environment), '--expected-count', '199',
                       '--output', str(output / 'environment-check.json')])
run('freeze', [str(uv), 'pip', 'freeze', '--python', python])
report['passed'] = True
report['finished_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
save()
print(json.dumps({'passed': True, 'report': str(output / 'report.json'),
                  'environment': str(environment), 'gpu_serving_validated': False}))
