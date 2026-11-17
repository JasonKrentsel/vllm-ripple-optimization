"""Initialize persistent models and exec the tested memory guard in foreground."""
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time

ROOT = Path('/workspace/ripple-opt')
PORTABLE = Path('/opt/ripple/portable')
PYTHON = ROOT / 'venvs/vllm-offline-check-001/bin/python'


def load_launcher():
    spec = importlib.util.spec_from_file_location('portable_launcher', PORTABLE / 'launch.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def publish_current(root, run_id):
    # Runs persist across container recreation; preserve each generated config too.
    directory = root / 'deployments' / run_id
    shutil.copyfile(root / (run_id + '.json'), directory / 'config.json')
    current = root / 'deployments' / 'current.json'
    temporary = current.with_suffix('.tmp')
    temporary.write_text(json.dumps({'run_id': run_id}) + '\n', encoding='utf-8')
    temporary.replace(current)


def main():
    import fcntl  # Linux-only; never imports CUDA in the container supervisor.
    profile = os.environ.get('RIPPLE_PROFILE', 'standard')
    if profile not in ('standard', 'fair'):
        raise ValueError('RIPPLE_PROFILE must be standard or fair')
    launcher = load_launcher()
    # Verify immutable bytes before running the model download helper.
    launcher.verify_package()
    launcher.verify_runtime(ROOT)
    # Serialize writers sharing the models volume and retain ownership through
    # exec, so a second container cannot race downloads or the same deployment.
    model_root = Path('/workspace/models')
    model_root.mkdir(parents=True, exist_ok=True)
    lock_fd = os.open(model_root / '.ripple-owner.lock', os.O_CREAT | os.O_RDWR, 0o600)
    fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    os.set_inheritable(lock_fd, True)
    (ROOT / 'deployments').mkdir(parents=True, exist_ok=True)
    (ROOT / 'deployments/current.json').unlink(missing_ok=True)
    print('Restoring/verifying pinned target and draft model files in the models volume.', flush=True)
    subprocess.run([str(PYTHON), '-I', '-B', str(PORTABLE / 'vendor/restore_models.py'),
                    '--manifest', str(ROOT / 'models.lock.json'),
                    '--models-root', '/workspace/models'], check=True)
    run_id = f'docker-{profile}-{time.time_ns()}-{secrets.token_hex(3)}'
    # The unchanged portable launcher verifies environment/models/toolchain and GPU
    # in exiting probe processes. Prepare-only lets Docker own the foreground guard.
    launcher.main(['--profile', profile, '--run-id', run_id, '--prepare-only'])
    publish_current(ROOT, run_id)
    config = ROOT / (run_id + '.json')
    print(f'Starting {profile}; server log: {ROOT / "runs" / run_id / "server.log"}', flush=True)
    sys.stdout.flush()
    os.execv(str(PYTHON), [str(PYTHON), str(ROOT / 'serve_guarded.py'), str(config)])


if __name__ == '__main__':
    main()
