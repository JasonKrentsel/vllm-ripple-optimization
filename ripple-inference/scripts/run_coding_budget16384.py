"""One separately bound natural coding-budget diagnostic on the owned A server."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path('/workspace/ripple-opt')
PYTHON = ROOT / 'venvs/vllm-offline-check-001/bin/python'
EXPECTED = '0956bb04d98b461e2991886a9c2518c58a9c88c4904d1cc761be175cebf27b93'
GPU = 'GPU-1aaf8f38-ab38-e99b-e8a6-b0d39085b2be'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id', choices=('candidate-vllm-width15-persistent-026', 'candidate-vllm-width15-prefillfair-027'))
    parser.add_argument('--controller-commit', required=True)
    args = parser.parse_args()
    run = ROOT / 'runs' / args.run_id
    prepared = ROOT / 'prepared-coding-short-c1-cap16384.json'
    out = run / 'coding-budget16384-controller'
    if out.exists() or digest(prepared) != EXPECTED:
        raise RuntimeError('Preserve prior evidence or restore exact prepared bytes')
    if subprocess.check_output(['nvidia-smi', '--query-gpu=uuid', '--format=csv,noheader'], text=True).strip() != GPU:
        raise RuntimeError('Wrong GPU')
    previous = json.loads((run / 'context-controller-001/summary.json').read_text())
    if previous['completed'] is not True:
        raise RuntimeError('Original context matrix must finish first')
    bindings = {name: digest(run / name) for name in ('inputs-manifest.json', 'config.json', 'inputs-manifest.context001.json', 'inputs-manifest.budget001.json')}

    def verify():
        state = json.loads((run / 'state.json').read_text())
        if state['phase'] != 'ready' or state['run_id'] != args.run_id or state['sampled_peak_gpu_memory_bytes'] >= 70_000_000_000:
            raise RuntimeError('Guard unavailable or memory gate failed')
        argv = (Path('/proc') / str(state['supervisor_pid']) / 'cmdline').read_bytes().split(b'\0')
        if str(ROOT / 'serve_guarded.py').encode() not in argv or str(ROOT / (args.run_id + '.json')).encode() not in argv:
            raise RuntimeError('Supervisor identity changed')
        if digest(prepared) != EXPECTED or any(digest(run / n) != h for n, h in bindings.items()):
            raise RuntimeError('Bound inputs changed')
        return state

    verify()
    out.mkdir()
    (out / 'controller.py').write_bytes(Path(__file__).read_bytes())
    (out / prepared.name).write_bytes(prepared.read_bytes())
    report = {'run_id': args.run_id, 'controller_commit': args.controller_commit, 'controller_sha256': digest(Path(__file__)),
              'prepared_sha256': EXPECTED, 'bindings_sha256': bindings, 'steps': [], 'completed': False,
              'scope': 'Separate matched16384-cap natural diagnostic. Original capped cases remain unchanged. Orchestration completion is not speed qualification.'}

    def save():
        (out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')

    def execute(name, argv, required=True):
        row = {'name': name, 'argv': list(map(str, argv)), 'started_unix': time.time(), 'state_before': verify()}
        report['steps'].append(row)
        save()
        with (out / (name + '.log')).open('x') as log:
            result = subprocess.run(row['argv'], stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        row.update(returncode=result.returncode, finished_unix=time.time(), state_after=verify())
        save()
        if required and result.returncode:
            raise RuntimeError('Control failure: ' + name)

    auth = [PYTHON, ROOT / 'run_authenticated.py', PYTHON]
    stage = run / 'coding-short-c1-cap16384'
    try:
        execute('reset', auth + [ROOT / 'reset_owned_prefix.py', args.run_id, '--label', 'coding-short-c1-cap16384'])
        execute('generation', auth + ['-B', ROOT / 'speed-bench/run_speed.py', '--engine', 'vllm', '--model', 'ripple',
                '--base-url', 'http://127.0.0.1:8000', '--api-key-env', 'VLLM_API_KEY', '--tokenizer', '/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4',
                '--prepared', prepared, '--categories', 'coding', '--contexts', 'short', '--concurrencies', '1',
                '--reasoning-oracle', ROOT / 'reasoning-cases-v2/oracle.py', '--reasoning-tasks', ROOT / 'reasoning-cases-v2/tasks.json',
                '--code-tasks', ROOT / 'bench-expanded/tasks.json', '--repeats', '1', '--window-tokens', '512', '--min-reasoning-tokens', '1024',
                '--server-manifest', run / 'inputs-manifest.json', '--cache-label', 'coding-budget16384-reset-before-case',
                '--max-cases', '1', '--timeout', '600', '--memory-limit-bytes', '70000000000', '--output', stage], required=False)
        execute('snapshot', [PYTHON, ROOT / 'snapshot_evidence.py', args.run_id, '--label', 'after-coding-short-c1-cap16384'])
        execute('strict', [PYTHON, ROOT / 'cache-control-v002/validate_matrix_streams.py', '--stage-dir', stage,
                '--strict-dir', ROOT / 'bench-v3-r2', '--output', run / 'strict-coding-short-c1-cap16384.json'], required=False)
        report['completed'] = True
    except Exception as exc:
        report['error'] = type(exc).__name__ + ': ' + str(exc)
        raise
    finally:
        report['finished_unix'] = time.time()
        save()


if __name__ == '__main__':
    main()
