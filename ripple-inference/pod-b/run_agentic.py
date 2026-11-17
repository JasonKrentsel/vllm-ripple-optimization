"""Sequential frozen agentic tuning suites on owned Pod B; no server changes."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path('/workspace/ripple-opt')
PYTHON = ROOT / 'venvs/vllm-offline-check-001/bin/python'
DEADLINE = datetime.datetime(2026, 11, 17, 7, 9, 59, tzinfo=datetime.timezone.utc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id', choices=('pod-b-fp8-width15-candidate-002', 'pod-b-fp8-width7-repeat-003', 'pod-b-fp8-width15-prefillfair-004'))
    parser.add_argument('--server-manifest', type=Path)
    args = parser.parse_args()
    run = ROOT / 'runs' / args.run_id
    server_manifest = args.server_manifest or run / 'inputs-manifest.json'
    if server_manifest.resolve().parent != run.resolve() or not server_manifest.is_file():
        raise RuntimeError('Server manifest must be an existing file in the owned run')
    out = run / 'agentic-controller-001'
    if out.exists():
        raise RuntimeError('Preserve existing controller evidence')
    gpu = subprocess.check_output(['nvidia-smi', '--query-gpu=uuid', '--format=csv,noheader'], text=True).strip()
    if gpu != 'GPU-24e0b34a-47c3-c754-8cbb-d7e7f8730d6d':
        raise RuntimeError('Not the explicitly owned Pod B GPU')
    initial_hashes = {name: hashlib.sha256((run / name).read_bytes()).hexdigest()
                      for name in (server_manifest.name, 'config.json')}
    capacity = json.loads((run / 'capacity/capacity-evidence.json').read_text())
    if capacity['strict_sampled_overlap_gate_pass'] is not True or capacity['no_observed_preemptions'] is not True:
        raise RuntimeError('Required independent capacity gate unavailable')

    def ready():
        if datetime.datetime.now(datetime.timezone.utc) >= DEADLINE:
            raise RuntimeError('Goal deadline reached')
        state = json.loads((run / 'state.json').read_text())
        if state['phase'] != 'ready' or state['run_id'] != args.run_id:
            raise RuntimeError('Owned server not ready')
        argv = (Path('/proc') / str(state['supervisor_pid']) / 'cmdline').read_bytes().split(b'\0')
        if str(ROOT / 'serve_guarded.py').encode() not in argv or str(ROOT / (args.run_id + '.json')).encode() not in argv:
            raise RuntimeError('Owned supervisor identity differs')
        if state['sampled_peak_gpu_memory_bytes'] > 70_000_000_000:
            raise RuntimeError('Whole-device memory requirement violated')
        for name, digest in initial_hashes.items():
            if hashlib.sha256((run / name).read_bytes()).hexdigest() != digest:
                raise RuntimeError('Server input binding changed')
        return state

    before = ready()
    out.mkdir()
    (out / 'controller.py').write_bytes(Path(__file__).read_bytes())
    report = {'run_id': args.run_id, 'gpu_uuid': gpu, 'input_binding_sha256': initial_hashes,
              'server_manifest': str(server_manifest),
              'controller_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'state_before': before, 'steps': [], 'completed': False,
              'scope': 'Frozen real agentic tuning C1/C2. Preserve suite failures; no overall speed qualification is inferred from successful command orchestration.'}

    def save():
        (out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')

    def execute(name, command, required=True):
        state = ready()
        row = {'name': name, 'argv': list(map(str, command)), 'started_unix': time.time(), 'state_before': state}
        report['steps'].append(row)
        save()
        with (out / (name + '.log')).open('x') as log:
            result = subprocess.run(row['argv'], stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        row.update(returncode=result.returncode, finished_unix=time.time(), state_after=ready())
        save()
        if required and result.returncode:
            raise RuntimeError('Control step failed: ' + name)

    auth = [PYTHON, ROOT / 'run_authenticated.py', PYTHON]
    try:
        for concurrency in (1, 2):
            label = 'agentic-tuning-c' + str(concurrency)
            execute(label + '-reset', auth + [ROOT / 'reset_owned_prefix.py', args.run_id, '--label', label])
            execute(label, auth + [ROOT / 'bench-v3-r2/ripple_bench.py', 'bench', '--engine', 'vllm',
                    '--base-url', 'http://127.0.0.1:8000', '--model', 'ripple', '--api-key-env', 'VLLM_API_KEY',
                    '--tokenizer', '/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4', '--tasks-file',
                    ROOT / 'matrix-plan-003/agentic-tasks-headroom.json', '--split', 'tuning', '--concurrency',
                    str(concurrency), '--repeats', '1', '--max-turns', '8', '--max-tokens', '8192',
                    '--temperature', '0', '--timeout', '600', '--memory-limit-bytes', '70000000000',
                    '--label', 'matrix003-' + label + '-matrix002-local-cache-reset-per-group',
                    '--output', run / ('matrix003-' + label)], required=False)
            execute(label + '-snapshot', [PYTHON, ROOT / 'snapshot_evidence.py', args.run_id, '--label', 'after-' + label])
        report['completed'] = True
    except Exception as exc:
        report['error'] = type(exc).__name__ + ': ' + str(exc)
        raise
    finally:
        report['finished_unix'] = time.time()
        save()
    print(json.dumps({'completed': True, 'output': str(out)}))


if __name__ == '__main__':
    main()
