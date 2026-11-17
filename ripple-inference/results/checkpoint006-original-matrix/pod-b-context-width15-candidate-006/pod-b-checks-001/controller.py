"""Run the frozen feature/capacity/speed checks on the explicitly owned Pod B.

This is command orchestration only: it does not start or stop a server, change
engine parameters, or implement benchmark metrics. Every child uses the frozen
016 input snapshot. Capacity stress is deliberately separate from quality.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path('/workspace/ripple-opt')
PYTHON = ROOT / 'venvs/vllm-offline-check-001/bin/python'
GPU_UUID = 'GPU-24e0b34a-47c3-c754-8cbb-d7e7f8730d6d'
ALLOWED = {'pod-b-fp8-width7-control-001', 'pod-b-fp8-width15-candidate-002', 'pod-b-fp8-width7-repeat-003', 'pod-b-fp8-width15-prefillfair-004', 'pod-b-context-width7-control-005', 'pod-b-context-width15-candidate-006'}
DEADLINE = datetime.datetime(2026, 11, 17, 7, 9, 59, tzinfo=datetime.timezone.utc)
STAGES = ('general-short-c1', 'general-short-c2', 'reasoning-short-c1')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id', choices=sorted(ALLOWED))
    parser.add_argument('--matrix-only', action='store_true', help='Reuse already passed feature/capacity evidence; do not rerun those requests')
    parser.add_argument('--label', choices=('001', '002'), default='001')
    parser.add_argument('--stages', nargs='+', choices=STAGES + ('coding-short-c1', 'coding-short-c2'), default=STAGES)
    parser.add_argument('--server-manifest', type=Path)
    parser.add_argument('--gates-only', action='store_true', help='Run feature and capacity gates only; no old speed matrix')
    args = parser.parse_args()
    if args.matrix_only and args.label == '001':
        parser.error('Preserve the initial attempt; matrix-only retry requires label002')
    if args.matrix_only and args.gates_only:
        parser.error('Choose matrix-only or gates-only, not both')
    run = ROOT / 'runs' / args.run_id
    server_manifest = args.server_manifest or run / 'inputs-manifest.json'
    if server_manifest.resolve().parent != run.resolve() or not server_manifest.is_file():
        raise RuntimeError('Server manifest must be an existing file in the owned run')
    output = run / ('pod-b-checks-' + args.label)
    if output.exists():
        raise RuntimeError('Preserve the previous checks; output already exists')
    uuid = subprocess.check_output(['nvidia-smi', '--query-gpu=uuid', '--format=csv,noheader'], text=True).strip()
    if uuid != GPU_UUID:
        raise RuntimeError('This controller is restricted to the explicitly owned Pod B GPU')

    def require_ready():
        if datetime.datetime.now(datetime.timezone.utc) >= DEADLINE:
            raise RuntimeError('Goal deadline reached; do not start another check')
        state = json.loads((run / 'state.json').read_text())
        if state['run_id'] != args.run_id or state['phase'] != 'ready':
            raise RuntimeError('Owned guard is not ready')
        argv = (Path('/proc') / str(state['supervisor_pid']) / 'cmdline').read_bytes().split(b'\0')
        if str(ROOT / 'serve_guarded.py').encode() not in argv or str(ROOT / (args.run_id + '.json')).encode() not in argv:
            raise RuntimeError('Guard argv does not match the owned run')
        if state['sampled_peak_gpu_memory_bytes'] > 70_000_000_000:
            raise RuntimeError('Recorded whole-device memory exceeds the requirement')

    require_ready()
    output.mkdir()
    (output / 'controller.py').write_bytes(Path(__file__).read_bytes())
    report = {'run_id': args.run_id, 'controller_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'gpu_uuid': uuid, 'started_unix': time.time(), 'steps': [], 'pass': False,
              'matrix_only_retry': args.matrix_only,
              'gates_only': args.gates_only,
              'requested_stages': list(args.stages),
              'server_manifest': str(server_manifest),
              'server_manifest_sha256': hashlib.sha256(server_manifest.read_bytes()).hexdigest(),
              'capacity_output_tokens': 2048,
              'scope': 'Frozen feature and capacity checks plus three cold-prefix matrix groups. Capacity forces length and is not quality evidence.'}

    def save():
        (output / 'summary.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')

    def execute(name, command, required=True):
        require_ready()
        if args.matrix_only and name in ('smoke', 'capacity-reset', 'capacity', 'capacity-audit'):
            return True
        row = {'name': name, 'argv': list(map(str, command)), 'started_unix': time.time()}
        report['steps'].append(row)
        save()
        with (output / (name + '.log')).open('x') as handle:
            result = subprocess.run(row['argv'], stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT)
        row.update(returncode=result.returncode, finished_unix=time.time())
        save()
        if result.returncode and required:
            raise RuntimeError('Check failed: ' + name)
        return result.returncode == 0

    auth = [PYTHON, ROOT / 'run_authenticated.py', PYTHON]
    common = ['--engine', 'vllm', '--base-url', 'http://127.0.0.1:8000', '--model', 'ripple',
              '--api-key-env', 'VLLM_API_KEY', '--tokenizer', '/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4',
              '--memory-limit-bytes', '70000000000']
    try:
        execute('smoke', auth + [ROOT / 'bench-v3-r2/ripple_bench.py', 'smoke'] + common +
                ['--output', run / 'smoke', '--max-tokens', '2048', '--timeout', '300'])
        if json.loads((run / 'smoke/summary.json').read_text())['pass'] is not True:
            raise RuntimeError('Feature gate failed')
        execute('capacity-reset', auth + [ROOT / 'reset_owned_prefix.py', args.run_id, '--label', 'capacity2048'])
        execute('capacity', auth + [ROOT / 'bench-v3-r2/ripple_bench.py', 'capacity'] + common +
                ['--output', run / 'capacity', '--max-tokens', '2048', '--timeout', '1800', '--concurrency', '2',
                 '--context-tokens', '131072'])
        execute('capacity-audit', [PYTHON, ROOT / 'bench-v3-r2/capacity_evidence.py', run / 'capacity'])
        capacity = json.loads((run / 'capacity/capacity-evidence.json').read_text())
        if capacity['strict_sampled_overlap_gate_pass'] is not True or capacity['no_observed_preemptions'] is not True:
            raise RuntimeError('Strict simultaneous-capacity gate failed')
        if args.matrix_only:
            report['reused_evidence_sha256'] = {name: hashlib.sha256((run / name).read_bytes()).hexdigest()
                                              for name in ('smoke/summary.json', 'capacity/capacity-evidence.json')}
        report['feature_capacity_pass'] = True
        speed_pass = []
        for stage in (() if args.gates_only else args.stages):
            stage_ok = execute(stage, auth + [ROOT / 'cache-control-v002/run_cold_stage.py', '--engine', 'vllm', '--stage', stage,
                    '--run-dir', run, '--server-manifest', server_manifest, '--python', PYTHON], required=False)
            strict_ok = execute(stage + '-strict', [PYTHON, ROOT / 'cache-control-v002/validate_matrix_streams.py',
                    '--stage-dir', run / ('matrix003-' + stage), '--output', run / ('strict-' + stage + '.json')], required=False)
            speed_pass.append(stage_ok and strict_ok)
        require_ready()
        report['all_speed_groups_qualified'] = all(speed_pass) if speed_pass else None
        report['pass'] = args.gates_only or all(speed_pass)
    except Exception as exc:
        report['error'] = type(exc).__name__ + ': ' + str(exc)
        raise
    finally:
        report['finished_unix'] = time.time()
        save()
    print(json.dumps({'pass': report['pass'], 'output': str(output)}))


if __name__ == '__main__':
    main()
