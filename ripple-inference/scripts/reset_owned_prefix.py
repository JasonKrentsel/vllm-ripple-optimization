"""Record one nonforcing vLLM prefix reset for an otherwise idle owned run."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import time


def validate_owned_supervisor(root, run_id, state, proc_root=Path('/proc')):
    """Verify exact live Python/script/config ownership before an operation."""
    pid = state.get('supervisor_pid')
    if type(pid) is not int or pid <= 0 or state.get('run_id') != run_id:
        raise RuntimeError('Recorded supervisor identity does not match run')
    proc = proc_root / str(pid)
    raw = (proc / 'cmdline').read_bytes()
    argv = [os.fsdecode(value) for value in raw[:-1].split(b'\0')]
    if not raw.endswith(b'\0') or len(argv) != 3 or not all(argv):
        raise RuntimeError('Expected exactly Python, guard script and config')
    cwd = Path(os.readlink(proc / 'cwd')).resolve(strict=True)

    def resolved(argument):
        path = Path(argument)
        return (path if path.is_absolute() else cwd / path).resolve(strict=True)

    interpreter = Path(os.readlink(proc / 'exe')).resolve(strict=True)
    if (not re.fullmatch(r'python(?:\d+(?:\.\d+)*)?(?:\.exe)?',
                         interpreter.name, flags=re.IGNORECASE)
            or resolved(argv[0]) != interpreter):
        raise RuntimeError('Live interpreter does not match Python argv')
    expected_script = (root / 'serve_guarded.py').resolve(strict=True)
    expected_config = (root / (run_id + '.json')).resolve(strict=True)
    if resolved(argv[1]) != expected_script or resolved(argv[2]) != expected_config:
        raise RuntimeError('Live script/config do not belong to this run')
    live = json.loads(expected_config.read_text(encoding='utf-8'))
    recorded = json.loads(
        (root / 'runs' / run_id / 'config.json').read_text(encoding='utf-8'))
    if (not isinstance(live, dict) or not isinstance(recorded, dict)
            or live.get('run_id') != run_id or recorded.get('run_id') != run_id
            or json.dumps(live, sort_keys=True, allow_nan=False)
            != json.dumps(recorded, sort_keys=True, allow_nan=False)):
        raise RuntimeError('Live config differs from recorded run config')


p = argparse.ArgumentParser(description=__doc__)
p.add_argument('run_id')
p.add_argument('--label', required=True)
a = p.parse_args()
if not all(re.fullmatch(r'[a-z0-9-]+', s) for s in [a.run_id,a.label]):
    p.error('Use safe run and evidence identifiers')
root = Path('/workspace/ripple-opt')
helper = root/'cache-control-v002/run_cold_stage.py'
if hashlib.sha256(helper.read_bytes()).hexdigest() != 'dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579':
    raise RuntimeError('Reviewed cache helper changed')
spec = importlib.util.spec_from_file_location('reviewed_cache_control',helper)
cache = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cache)
run = root/'runs'/a.run_id
state = json.loads((run/'state.json').read_text())
cfg = json.loads((run/'config.json').read_text())
if state['run_id'] != a.run_id or state['phase'] != 'ready':
    raise RuntimeError('Owned run is not ready')
validate_owned_supervisor(root, a.run_id, state)
key = os.environ['VLLM_API_KEY']
http = cache.LocalHTTP(cfg['base_url'],key)
out = run/('prefix-reset-'+a.label)
out.mkdir(exist_ok=False)

def save(name,value):
    text = value if isinstance(value,str) else json.dumps(value,indent=2,allow_nan=False)
    (out/name).write_text(text.replace(key,'[REDACTED_CREDENTIAL]'))

def snapshot(name):
    response = http.request('/metrics')
    if response['status'] != 200:
        raise RuntimeError('Metrics unavailable')
    save(name+'.prom',response['body'])
    parsed = cache.parse_metrics(response['body'],'vllm')
    cache.require_idle(parsed,'vllm')
    return parsed

first = snapshot('before-idle')
time.sleep(1)
before = snapshot('before-reset')
if cache.selected_values(first,cache.COUNTERS['vllm']) != cache.selected_values(before,cache.COUNTERS['vllm']):
    raise RuntimeError('Counter activity during idle check')
response = http.request('/reset_prefix_cache?reset_running_requests=false&reset_external=false',method='POST',credential='admin')
save('reset-response.json',response)
if not cache.reset_succeeded('vllm',response):
    raise RuntimeError('Reset was not explicitly confirmed')
time.sleep(1)
after = snapshot('after-reset')
if cache.selected_values(before,cache.COUNTERS['vllm']) != cache.selected_values(after,cache.COUNTERS['vllm']):
    raise RuntimeError('Counter continuity changed across reset')
save('summary.json',{'pass':True,'run_id':a.run_id,'label':a.label,'reset_confirmed':True,
                    'recorded_unix':time.time(),'helper_sha256':hashlib.sha256(helper.read_bytes()).hexdigest(),
                    'driver_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    'scope':'Owned idle private-loopback vLLM reset. Route is not API-key protected. No inference was run by this helper.'})
print(json.dumps({'pass':True,'evidence':str(out)}))
