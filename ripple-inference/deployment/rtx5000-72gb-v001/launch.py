"""Verify pinned inputs, derive portable memory sizing and launch the owned guard.

This parent imports no CUDA/NVML library. The CUDA inventory child must exit
successfully before a separate NVML-only idle check and guard launch.
"""
import argparse
import copy
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import secrets
import shutil
import socket
import subprocess
import time
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = Path('/workspace/ripple-opt')
PYTHON = ROOT / 'venvs/vllm-offline-check-001/bin/python'
BUDGET = 66_794_182_411
CEILING = 70_000_000_000
MANIFEST_SHA = '445bc3df2321643b648d265cfb0b7fde7539bec70a86fe3e2da54b16f77cd626'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_new(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def verify_package():
    pins = json.loads((HERE / 'pins.json').read_bytes())
    for relative, expected in pins['files'].items():
        path = HERE / relative
        if path.is_symlink() or not path.resolve().is_relative_to(HERE) or sha(path) != expected:
            raise ValueError('Portable package hash differs: ' + relative)
    if sha(HERE / 'final028-inputs-manifest.json') != MANIFEST_SHA:
        raise ValueError('Final028 manifest differs')
    return pins


def verify_runtime(root):
    manifest = json.loads((HERE / 'final028-inputs-manifest.json').read_bytes())
    if len(manifest['files']) != 319:
        raise ValueError('Expected final028 319-file runtime epoch')
    seen = set()
    for row in manifest['files']:
        name = row['path']
        relative = PurePosixPath(name)
        path = root / name
        if (name in seen or relative.is_absolute() or '..' in relative.parts or '\\' in name
                or ':' in name or path.is_symlink() or not path.resolve().is_relative_to(root.resolve())):
            raise ValueError('Unsafe runtime manifest path')
        seen.add(name)
        if path.stat().st_size != row['bytes'] or sha(path) != row['sha256']:
            raise ValueError('Restored final028 runtime bytes differ: ' + name)
    models = json.loads((root / 'models.lock.json').read_bytes())
    if sum(len(m['files']) for m in models) != 19:
        raise ValueError('Expected 19 pinned model/tokenizer files')
    return manifest


def validate_idle(snapshot):
    if snapshot.get('nvml_device_count') != 1 or snapshot.get('compute_pids') != []:
        raise ValueError('Require one idle physical GPU with no compute processes')
    for key in ('nvml_total_bytes', 'nvml_free_bytes', 'nvml_used_bytes'):
        if type(snapshot.get(key)) is not int or not 0 <= snapshot[key] < 2**63:
            raise ValueError('Invalid physical memory inventory')
    total, free = snapshot['nvml_total_bytes'], snapshot['nvml_free_bytes']
    if free > total or total <= CEILING or free < BUDGET:
        raise ValueError('Physical memory cannot accommodate this deployment budget')
    if max(snapshot['nvml_used_bytes'], total - free) > 1024**3:
        raise ValueError('GPU is not idle under the unchanged guard threshold')


def derive_config(template, profile, run_id, probe, idle_after):
    validate_idle(probe['before_cuda'])
    validate_idle(idle_after['before_cuda'])
    if probe['before_cuda']['gpu_uuid'] != idle_after['before_cuda']['gpu_uuid']:
        raise ValueError('GPU identity changed between probe processes')
    if probe.get('cuda_device_count') != 1 or probe.get('sm') != [12, 0]:
        raise ValueError('Require one SM120 CUDA GPU')
    total, free = probe.get('cuda_total_bytes'), probe.get('cuda_free_bytes')
    if type(total) is not int or type(free) is not int or not BUDGET <= free <= total < 2**63:
        raise ValueError('Insufficient or invalid CUDA free/total memory')
    if probe.get('torch_version') != '2.14.0+cu132' or probe.get('torch_cuda') != '13.2':
        raise ValueError('Unexpected Torch/CUDA runtime')
    spec = importlib.util.spec_from_file_location('audited_memory_calculator', HERE / 'vendor/calculate_utilization.py')
    calculator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(calculator)
    sizing = calculator.calculate(total)
    if sizing['target_budget_bytes'] != BUDGET or sizing['pinned_formula_requested_bytes'] != BUDGET:
        raise ValueError('Audited sizing budget changed')
    cfg = copy.deepcopy(template)
    command = cfg['command']
    if command.count('--gpu-memory-utilization') != 1 or any(x in command for x in ('--kv-cache-memory-bytes', '--num-gpu-blocks-override')):
        raise ValueError('Unexpected allocation mode in template')
    command[command.index('--gpu-memory-utilization') + 1] = sizing['gpu_memory_utilization_argument']
    if profile == 'fair':
        command[command.index('--max-num-batched-tokens') + 1] = '2048'
        command.extend(['--long-prefill-token-threshold', '1024'])
    elif profile != 'standard':
        raise ValueError('Unknown profile')
    cfg.update(run_id=run_id, startup_timeout_seconds=3600, max_runtime_seconds=None,
               memory_limit_bytes=CEILING,
               hypothesis='Portable final028 sizing; profile=' + profile + '. Actual72GB capacity requires the documented smoke gates.',
               portable_deployment={'profile': profile, 'sizing': sizing, 'reference_manifest_sha256': MANIFEST_SHA,
                                    'operational_delta': 'Cold startup allowance3600s; persistent runtime; no kernel/core patch'})
    return cfg, sizing


def fresh_paths(root, run_id):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,95}', run_id):
        raise ValueError('Use a simple lowercase run ID')
    directory, config = root / 'deployments' / run_id, root / (run_id + '.json')
    for path in (directory, config, root / 'runs' / run_id):
        if path.exists() or path.is_symlink():
            raise FileExistsError('Refusing existing deployment path: ' + str(path))
    return directory, config


def checked(command, log, env, *, capture=False):
    result = subprocess.run(list(map(str, command)), stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env)
    with log.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError('Preflight failed; see ' + str(log))
    return result.stdout if capture else None


def wait_ready(root, run_id, process, timeout=3660):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError('Owned guard exited before live readiness')
        path = root / 'runs' / run_id / 'state.json'
        if path.exists():
            state = json.loads(path.read_bytes())
            if state['run_id'] != run_id or state['supervisor_pid'] != process.pid:
                raise RuntimeError('Guard state identity differs')
            if state.get('sampled_peak_gpu_memory_bytes', 0) >= CEILING:
                raise RuntimeError('Memory qualification failed; inspect owned guard')
            if state['phase'] == 'ready':
                key = (root / 'secrets/api.key').read_text().strip()
                request = urllib.request.Request('http://127.0.0.1:8000/v1/models', headers={'Authorization': 'Bearer ' + key})
                try:
                    with urllib.request.urlopen(request, timeout=5) as response:
                        models = json.loads(response.read())
                        healthy = response.status == 200 and any(m.get('id') == 'ripple' for m in models.get('data', []))
                except Exception:
                    healthy = False
                if healthy and process.poll() is None:
                    return state
            if state.get('exit_code') is not None or state['phase'] in ('memory_limit_exceeded', 'startup_timeout', 'runtime_limit_reached'):
                raise RuntimeError('Guard did not reach readiness; see ' + str(path))
        time.sleep(1)
    raise TimeoutError('Readiness wait expired; inspect the recorded owned guard PID, never kill by process name')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=('standard', 'fair'), default='standard')
    parser.add_argument('--run-id', default=None)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args(argv)
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        parser.error('Use the pinned Linux x86_64 container')
    run_id = args.run_id or ('rtx5000-72gb-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S') + '-' + secrets.token_hex(3))
    pins = verify_package()
    verify_runtime(ROOT)
    directory, config_path = fresh_paths(ROOT, run_id)
    template = json.loads((HERE / 'template-028.json').read_bytes())
    env = {k: os.environ[k] for k in ('HOME', 'USER', 'LOGNAME', 'LANG', 'LC_ALL', 'TZ', 'TMPDIR', 'LD_LIBRARY_PATH') if k in os.environ}
    env.update(template['env'])
    env.update(PATH=str(PYTHON.parent) + os.pathsep + template['env']['PATH'], PYTHONNOUSERSITE='1', UV_OFFLINE='1', UV_PYTHON_DOWNLOADS='never')
    uv = shutil.which('uv')
    if not uv or subprocess.check_output([uv, '--version'], text=True).split()[:2] != ['uv', '0.13.4']:
        raise RuntimeError('Install the pinned uv0.13.4 bootstrap first')
    with socket.socket() as check:
        check.settimeout(1)
        if check.connect_ex(('127.0.0.1', 8000)) == 0:
            raise RuntimeError('Port8000 is occupied; do not replace another server')
    directory.mkdir(parents=True, exist_ok=False)
    checked([PYTHON, '-I', '-B', HERE / 'vendor/verify_environment_v001.py', '--provenance', HERE / 'original-provenance.json',
             '--provenance-sha256', pins['original_provenance_sha256'], '--expected-prefix', PYTHON.parent.parent,
             '--expected-count', '199', '--output', directory / 'environment-check.json'], directory / 'environment-check.log', env)
    checked([uv, 'pip', 'check', '--python', PYTHON], directory / 'pip-check.log', env)
    checked([PYTHON, '-I', '-B', HERE / 'vendor/restore_models.py', '--manifest', ROOT / 'models.lock.json',
             '--models-root', '/workspace/models', '--verify-only'], directory / 'models-check.log', env)
    toolchain = {}
    for binary in ('/usr/local/cuda/bin/nvcc', '/usr/local/cuda/bin/ptxas', str(PYTHON.parent / 'ninja'), '/usr/bin/g++'):
        output = checked([binary, '--version'], directory / (Path(binary).name + '-version.log'), env, capture=True)
        if Path(binary).name in ('nvcc', 'ptxas') and 'release 13.2' not in output:
            raise RuntimeError('Expected CUDA13.2 compiler tools')
        toolchain[binary] = output
    probe = json.loads(checked([PYTHON, '-I', '-B', HERE / 'gpu_probe.py', 'cuda'], directory / 'cuda-probe.log', env, capture=True))
    idle = json.loads(checked([PYTHON, '-I', '-B', HERE / 'gpu_probe.py', 'nvml'], directory / 'post-cuda-idle.log', env, capture=True))
    cfg, sizing = derive_config(template, args.profile, run_id, probe, idle)
    if any(path.exists() or path.is_symlink() for path in (config_path, ROOT / 'runs' / run_id)):
        raise FileExistsError('Run/config appeared during preflight')
    write_new(config_path, cfg)
    command = [str(PYTHON), str(ROOT / 'serve_guarded.py'), str(config_path)]
    release_identity = {}
    for name, arguments in [('commit', ['rev-parse', 'HEAD']), ('describe', ['describe', '--tags', '--always', '--dirty'])]:
        result = subprocess.run(['git', '-C', str(HERE), *arguments], capture_output=True, text=True)
        release_identity[name] = result.stdout.strip() if result.returncode == 0 else None
    report = {'run_id': run_id, 'profile': args.profile, 'prepare_only': args.prepare_only,
              'source_checkout': release_identity,
              'config_path': str(config_path), 'config_sha256': sha(config_path), 'launch_command': command,
              'package_pins_sha256': sha(HERE / 'pins.json'), 'source_manifest_sha256': MANIFEST_SHA,
              'runtime_source_files_verified': 319, 'models_verified': 19, 'environment_count': 199,
              'gpu_probe': probe, 'idle_after_cuda_child_exit': idle, 'sizing': sizing,
              'toolchain': toolchain, 'guard_has_no_cuda_import': True,
              'scope': 'Pinned preflight and sizing translation. Actual72GB serving/capacity/speed is not established by preparation.'}
    write_new(directory / 'deployment.json', report)
    if args.prepare_only:
        print(json.dumps({'status': 'prepared', 'run_id': run_id, 'config': str(config_path), 'launch_command': command}))
        return 0
    with (directory / 'guard.log').open('x') as log:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    write_new(directory / 'launch-receipt.json', {'pid': process.pid, 'argv': command, 'config_sha256': sha(config_path), 'started_unix': time.time()})
    print(json.dumps({'status': 'starting', 'run_id': run_id, 'guard_pid': process.pid, 'state': str(ROOT / 'runs' / run_id / 'state.json')}), flush=True)
    state = wait_ready(ROOT, run_id, process)
    print(json.dumps({'status': 'ready', 'run_id': run_id, 'ready_after_seconds': state['ready_after_seconds'],
                      'next': 'Run the documented feature and independent dual128K capacity smoke; no agentic measurement is required.'}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
