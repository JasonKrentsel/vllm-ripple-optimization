"""Authenticated local readiness; never generates inference output."""
import json
import os
from pathlib import Path
import urllib.request

ROOT = Path('/workspace/ripple-opt')


def check(root=ROOT):
    run_id = json.loads((root / 'deployments/current.json').read_text())['run_id']
    state = json.loads((root / 'runs' / run_id / 'state.json').read_text())
    if (state['run_id'] != run_id or state['phase'] != 'ready'
            or state['sampled_peak_gpu_memory_bytes'] >= 70_000_000_000):
        raise RuntimeError('Guard is not ready within budget')
    for field in ('supervisor_pid', 'server_pid'):
        os.kill(state[field], 0)
    key = (root / 'secrets/api.key').read_text().strip()
    request = urllib.request.Request('http://127.0.0.1:8000/v1/models',
                                     headers={'Authorization': 'Bearer ' + key})
    with urllib.request.urlopen(request, timeout=5) as response:
        data = json.load(response)
    if not any(model.get('id') == 'ripple' for model in data.get('data', [])):
        raise RuntimeError('Expected model is unavailable')


if __name__ == '__main__':
    try:
        check()
    except Exception:
        # Never print headers, credentials or response bodies from a health probe.
        raise SystemExit(1)
