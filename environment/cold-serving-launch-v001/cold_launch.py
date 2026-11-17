"""CPU preflight and explicit detached launch through the unchanged existing guard.

Default mode is check. Only --mode launch starts the GPU-owning guard.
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

HERE = Path(__file__).resolve().parent
FORBIDDEN = (
    'TRITON_CACHE_MANAGER', 'TRITON_REMOTE_CACHE_BACKEND', 'TRITON_KERNEL_OVERRIDE',
    'TRITON_PTXAS_PATH', 'TRITON_PTXAS_BLACKWELL_PATH', 'TRITON_LIBCUDA_PATH',
    'FLASHINFER_CUBINS_REPOSITORY', 'FLASHINFER_DISABLE_JIT',
    'FLASHINFER_DISABLE_VERSION_CHECK', 'FLASHINFER_CUBIN_CHECKSUM_DISABLED',
    'FLASHINFER_NVCC', 'FLASHINFER_CXX_LAUNCHER', 'FLASHINFER_NVCC_LAUNCHER',
    'FLASHINFER_TACTICS_BLOCKLIST', 'FLASHINFER_AUTOTUNER_LOAD_FROM_FILE',
    'VLLM_DISABLE_COMPILE_CACHE', 'VLLM_ATTENTION_BACKEND', 'VLLM_PLUGINS',
    'CUDA_FORCE_PTX_JIT', 'CUDA_FORCE_JIT', 'CUDA_DISABLE_PTX_JIT',
    'CUDA_DISABLE_JIT', 'CUDA_CACHE_DISABLE', 'CUTE_DSL_LIBS', 'CUTE_DSL_NO_CACHE',
    'TORCHINDUCTOR_FX_GRAPH_REMOTE_CACHE', 'TORCHINDUCTOR_AUTOTUNE_REMOTE_CACHE',
    'TORCHINDUCTOR_BUNDLED_AUTOTUNE_REMOTE_CACHE',
)
COMPILER_ENV = ('CUDA_HOME', 'CUDA_PATH', 'LD_LIBRARY_PATH', 'TORCH_CUDA_ARCH_LIST',
                'FLASHINFER_CUDA_ARCH_LIST', 'CC', 'CXX', 'CUDACXX', 'OMP_NUM_THREADS')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def load_checked(path, expected):
    require(sha(path) == expected, 'Input SHA256 mismatch: ' + str(path))
    return json.loads(Path(path).read_text())


def validate_roots(cold, run, workspace):
    workspace = workspace.resolve(strict=True)
    resolved = []
    for path in (cold, run):
        require(path.is_absolute(), 'Runtime/cache root must be absolute')
        require(not path.exists() and not path.is_symlink(), 'Refusing existing runtime/cache root: ' + str(path))
        value = path.resolve()
        require(value.is_relative_to(workspace) and value != workspace, 'Runtime/cache root escapes workspace')
        require(value == path, 'Runtime/cache root traverses symlink or dot segments')
        resolved.append(value)
    require(not resolved[0].is_relative_to(resolved[1]) and not resolved[1].is_relative_to(resolved[0]),
            'Runtime and cache roots overlap')


def validate_environment(environ, original):
    present = [key for key in FORBIDDEN if key in environ]
    require(not present, 'Refusing inherited override/remote variables: ' + ', '.join(present))
    changed = [key for key in COMPILER_ENV if environ.get(key) != original.get(key)]
    require(not changed, 'Compiler/environment differs from recorded baseline: ' + ', '.join(changed))


def validate_config(config, baseline, pins):
    require(config['run_id'] == pins['run_id'], 'Unexpected run id')
    require(config['command'][0] == pins['venv'] + '/bin/vllm', 'Wrong restored executable')
    require(config['command'][1:] == baseline['command'][1:], 'Serving parameters differ from baseline005')
    ignored = {'run_id', 'hypothesis', 'command', 'env'}
    require({k:v for k,v in config.items() if k not in ignored} ==
            {k:v for k,v in baseline.items() if k not in ignored}, 'Guard controls differ from baseline005')
    require(not baseline.get('env'), 'Unexpected baseline environment requires explicit re-audit')


def inspect_tools(provenance, environ, venv):
    checked = []
    for original in provenance['tools']:
        argv = original['argv']
        # Deliberately no nvidia-smi, NVML, CUDA initialization or GPU query.
        if Path(argv[0]).name == 'nvidia-smi':
            continue
        require(original.get('returncode') == 0, 'Original tool command did not pass')
        executable = shutil.which(argv[0], path=environ['PATH'])
        require(executable is not None, 'Missing tool: ' + argv[0])
        result = subprocess.run([executable, *argv[1:]], env=environ, capture_output=True,
                                text=True, timeout=30, check=False)
        output = result.stdout + result.stderr
        require(result.returncode == 0 and output == original['output'], 'Toolchain metadata differs: ' + argv[0])
        checked.append({'argv': [executable, *argv[1:]], 'returncode': result.returncode,
                        'output': output, 'path_resolved': str(Path(executable).resolve()),
                        'sha256': sha(executable),
                        'validation': 'Version/output matches original; original binary hash unavailable'})
    python = venv / 'bin/python'
    result = subprocess.run([str(python), '-I', '-B', '-c',
                             'import json,sys;print(json.dumps({"version":sys.version,"prefix":sys.prefix,"base_prefix":sys.base_prefix}))'],
                            env=environ, text=True, capture_output=True, timeout=30, check=True)
    info = json.loads(result.stdout)
    require(info['version'] == provenance['python'], 'Python build metadata differs from original')
    require(Path(info['prefix']).resolve() == venv.resolve() and info['prefix'] != info['base_prefix'],
            'Restored Python is not the expected virtualenv')
    return checked, info


def preflight(args):
    require(platform.system() == 'Linux' and platform.machine() == 'x86_64', 'Linux x86_64 required')
    pins = json.loads((HERE / 'pins.json').read_text())
    config = load_checked(HERE / 'cold-vllm-baseline-014.json', pins['config_sha256'])
    baseline = load_checked(args.baseline, pins['baseline_sha256'])
    provenance = load_checked(args.provenance, pins['provenance_sha256'])
    require(sha(args.guard) == pins['guard_sha256'], 'Guard hash changed; re-audit rather than silently substitute')
    validate_config(config, baseline, pins)
    cold, run, venv = Path(pins['cold_root']), Path(pins['runtime_root']), Path(pins['venv'])
    validate_roots(cold, run, Path('/workspace/ripple-opt'))
    validate_environment(os.environ, provenance['environment'])
    package_report = json.loads(args.environment_report.read_text())
    require(package_report.get('passed') is True and package_report.get('observed_count') == 199,
            'Fresh offline package verification report is not passing/199')
    require(package_report.get('provenance_sha256') == pins['provenance_sha256'] and
            Path(package_report.get('sys_prefix', '')).resolve() == venv.resolve(),
            'Package report has wrong provenance/environment')
    require(venv.is_dir() and (venv / 'bin/vllm').is_file(), 'Restored environment missing')
    shebang = (venv / 'bin/vllm').read_text().splitlines()[0]
    require(shebang == '#!' + str(venv / 'bin/python'), 'vLLM entrypoint points outside restored environment')
    env = {**os.environ, **config['env']}
    env['PATH'] = str(venv / 'bin') + os.pathsep + config['env']['PATH']
    for key, value in config['env'].items():
        if value.startswith(str(cold) + '/'):
            require(Path(value).resolve().is_relative_to(cold), 'Cache path escapes cold root')
    tools, python = inspect_tools(provenance, env, venv)
    report = {'passed': True, 'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'run_id': pins['run_id'], 'cold_root': str(cold), 'runtime_root': str(run),
              'runtime_roots_absent': True, 'config_sha256': pins['config_sha256'],
              'baseline_sha256': pins['baseline_sha256'], 'guard_sha256': pins['guard_sha256'],
              'provenance_sha256': pins['provenance_sha256'],
              'environment_report_sha256': sha(args.environment_report), 'helper_sha256': sha(__file__),
              'pins_sha256': sha(HERE / 'pins.json'), 'python': python, 'tools': tools,
              'environment_delta': config['env'], 'effective_engine_path': env['PATH'],
              'gpu_accessed_by_preflight': False, 'network_namespace_isolation': False,
              'limitation': 'Per-library offline controls; no OS network isolation. Cold serving not yet passed.'}
    return pins, config, report, env


def launch(args, pins, config, report, env):
    cold, run = Path(pins['cold_root']), Path(pins['runtime_root'])
    # Repeat immediately before the exclusive mkdir. Never reuse/delete old roots.
    validate_roots(cold, run, Path('/workspace/ripple-opt'))
    cold.mkdir(mode=0o700, parents=False, exist_ok=False)
    inputs = cold / 'inputs'
    inputs.mkdir(mode=0o700)
    for name, source in [('serve_guarded.py', args.guard), ('baseline005.json', args.baseline),
                         ('provenance.json', args.provenance), ('environment-report.json', args.environment_report),
                         ('cold_launch.py', Path(__file__)), ('pins.json', HERE / 'pins.json')]:
        shutil.copyfile(source, inputs / name)
    require(sha(inputs / 'serve_guarded.py') == pins['guard_sha256'], 'Copied guard hash mismatch')
    # Preserve exact config bytes, not a reserialized copy.
    shutil.copyfile(HERE / 'cold-vllm-baseline-014.json', inputs / 'config.json')
    require(sha(inputs / 'config.json') == pins['config_sha256'], 'Copied config hash mismatch')
    for value in config['env'].values():
        if value.startswith(str(cold) + '/'):
            Path(value).mkdir(parents=True, exist_ok=True)
    (cold / 'preflight.json').write_text(json.dumps(report, indent=2) + '\n')
    argv = [pins['venv'] + '/bin/python', str(inputs / 'serve_guarded.py'), str(inputs / 'config.json')]
    with (cold / 'guard.log').open('x') as log:
        proc = subprocess.Popen(argv, cwd='/workspace/ripple-opt', env=env,
                                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                start_new_session=True, close_fds=True)
    receipt = {'guard_pid': proc.pid, 'guard_session_leader_pid': proc.pid,
               'argv': argv, 'run_id': pins['run_id'], 'cold_root': str(cold),
               'phase': 'detached_guard_spawned_not_readiness',
               'guard_log': str(cold / 'guard.log'), 'run_state': str(run / 'state.json')}
    (cold / 'launch-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['check', 'launch'], default='check')
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--guard', type=Path, required=True)
    parser.add_argument('--provenance', type=Path, required=True)
    parser.add_argument('--environment-report', type=Path, required=True)
    args = parser.parse_args()
    try:
        pins, config, report, env = preflight(args)
        print(json.dumps(report if args.mode == 'check' else launch(args, pins, config, report, env), indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({'passed': False, 'error_type': type(exc).__name__, 'reason': str(exc)}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
