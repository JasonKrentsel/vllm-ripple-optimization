"""Sequential owned-Pod-A orchestration of the frozen meaningful context matrix."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path('/workspace/ripple-opt')
PACKAGE_ROOT = ROOT / 'context-sweep-v001'
PYTHON = ROOT / 'venvs/vllm-offline-check-001/bin/python'
GPU = 'GPU-1aaf8f38-ab38-e99b-e8a6-b0d39085b2be'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id', choices=('candidate-vllm-width15-persistent-026', 'candidate-vllm-width15-prefillfair-027'))
    parser.add_argument('--source-lock-sha256', required=True)
    parser.add_argument('--prepared-audit-sha256', required=True)
    args = parser.parse_args()
    run = ROOT / 'runs' / args.run_id
    package = PACKAGE_ROOT / 'context-matrix-v001'
    prepared = ROOT / 'prepared/context-matrix-v001'
    out = run / 'context-controller-001'
    if out.exists():
        raise RuntimeError('Preserve prior controller evidence')
    if subprocess.check_output(['nvidia-smi', '--query-gpu=uuid', '--format=csv,noheader'], text=True).strip() != GPU:
        raise RuntimeError('Not the owned Pod A GPU')
    capacity = json.loads((run / 'capacity/capacity-evidence.json').read_text())
    if capacity['strict_sampled_overlap_gate_pass'] is not True or capacity['no_observed_preemptions'] is not True:
        raise RuntimeError('Required capacity gate unavailable')
    bindings = {name: digest(run / name) for name in ('inputs-manifest.json', 'config.json', 'inputs-manifest.context001.json')}

    def verify():
        state = json.loads((run / 'state.json').read_text())
        if state['phase'] != 'ready' or state['run_id'] != args.run_id or state['sampled_peak_gpu_memory_bytes'] >= 70_000_000_000:
            raise RuntimeError('Owned guard not ready or memory requirement violated')
        argv = (Path('/proc') / str(state['supervisor_pid']) / 'cmdline').read_bytes().split(b'\0')
        if str(ROOT / 'serve_guarded.py').encode() not in argv or str(ROOT / (args.run_id + '.json')).encode() not in argv:
            raise RuntimeError('Supervisor identity differs')
        for name, expected in bindings.items():
            if digest(run / name) != expected:
                raise RuntimeError('Bound server/supplement changed: ' + name)
        lock_path, audit_path = package / 'source-lock.json', prepared / 'prepared-audit.json'
        if digest(lock_path) != args.source_lock_sha256 or digest(audit_path) != args.prepared_audit_sha256:
            raise RuntimeError('Frozen package or prepared audit changed')
        for relative, expected in json.loads(lock_path.read_text())['files'].items():
            path = (PACKAGE_ROOT / relative).resolve()
            if not path.is_relative_to(PACKAGE_ROOT) or digest(path) != expected:
                raise RuntimeError('Source lock mismatch: ' + relative)
        audit = json.loads(audit_path.read_text())
        for relative, expected in audit['prepared_sha256'].items():
            path = (prepared / relative).resolve()
            if not path.is_relative_to(prepared) or digest(path) != expected:
                raise RuntimeError('Prepared input changed: ' + relative)
        for name, expected in audit['tokenizer_sha256'].items():
            if digest(Path('/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4') / name) != expected:
                raise RuntimeError('Prepared tokenizer identity changed: ' + name)
        return state

    verify()
    order = [(context, c) for context, c in [('4k', 1), ('4k', 2), ('32k', 2), ('64k', 2), ('114k', 2), ('32k', 1), ('64k', 1), ('114k', 1)]]
    groups = ['meaningful-' + category + '-' + context + '-c' + str(c)
              for context, c in order for category in ('general', 'coding')]
    out.mkdir()
    (out / 'controller.py').write_bytes(Path(__file__).read_bytes())
    report = {'run_id': args.run_id, 'bindings_sha256': bindings, 'source_lock_sha256': args.source_lock_sha256,
              'isolated_package_root': str(PACKAGE_ROOT),
              'prepared_audit_sha256': args.prepared_audit_sha256, 'groups_planned': groups, 'steps': [],
              'completed': False, 'scope': 'Full sequential tuning matrix. Natural output only. Keep every failure/cap; command completion does not imply speed qualification.'}

    def save():
        (out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')

    def execute(name, argv, required=True):
        state = verify()
        row = {'name': name, 'argv': list(map(str, argv)), 'started_unix': time.time(), 'state_before': state}
        report['steps'].append(row)
        save()
        with (out / (name + '.log')).open('x') as log:
            result = subprocess.run(row['argv'], stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        row.update(returncode=result.returncode, finished_unix=time.time(), state_after=verify())
        save()
        if required and result.returncode:
            raise RuntimeError('Control failure: ' + name)

    auth = [PYTHON, ROOT / 'run_authenticated.py', PYTHON]
    try:
        for group in groups:
            execute(group + '-reset', auth + [ROOT / 'reset_owned_prefix.py', args.run_id, '--label', group])
            execute(group, auth + ['-B', package / 'run_speed.py', '--engine', 'vllm', '--model', 'ripple',
                    '--base-url', 'http://127.0.0.1:8000', '--api-key-env', 'VLLM_API_KEY', '--tokenizer',
                    '/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4', '--prepared', prepared / (group + '.json'),
                    '--categories', 'general,coding', '--contexts', '4k,32k,64k,114k', '--concurrencies', '1,2',
                    '--reasoning-oracle', package / 'oracle.py', '--reasoning-tasks', package / 'source-lock.json',
                    '--code-tasks', package / 'source-lock.json', '--server-manifest', run / 'inputs-manifest.json',
                    '--cache-label', 'context-v001-reset-before-group', '--max-cases', '1', '--timeout', '600',
                    '--memory-limit-bytes', '70000000000', '--output', run / ('context-v001-' + group)], required=False)
            execute(group + '-snapshot', [PYTHON, ROOT / 'snapshot_evidence.py', args.run_id, '--label', 'after-' + group])
            execute(group + '-strict', [PYTHON, ROOT / 'cache-control-v002/validate_matrix_streams.py',
                    '--stage-dir', run / ('context-v001-' + group), '--strict-dir', ROOT / 'bench-v3-r2',
                    '--output', run / ('strict-context-v001-' + group + '.json')], required=False)
        report['completed'] = True
    except Exception as exc:
        report['error'] = type(exc).__name__ + ': ' + str(exc)
        raise
    finally:
        report['finished_unix'] = time.time()
        save()
    print(json.dumps({'completed': True, 'groups': len(groups)}))


if __name__ == '__main__':
    main()
