"""Stop only the verified cold-launch guard using a Linux pidfd; stdlib only.

Never searches process names, signals a PID without a pidfd, or kills a group.
The unchanged guard is responsible for stopping its owned engine process group.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import select
import signal

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def validate_saved(cold, pins):
    require(cold.is_absolute() and cold.resolve(strict=True) == cold,
            'Cold root must be an existing absolute path without symlink indirection')
    require(str(cold) == pins['cold_root'], 'Cold root differs from pinned launch')
    receipt = load(cold / 'launch-receipt.json')
    preflight = load(cold / 'preflight.json')
    require(preflight.get('passed') is True, 'Preflight was not passing')
    pid = receipt.get('guard_pid')
    require(type(pid) is int and pid > 1 and pid != os.getpid(), 'Invalid owned guard PID')
    require(receipt.get('guard_session_leader_pid') == pid, 'Receipt guard session identity differs')
    for record in (receipt, preflight):
        require(record.get('run_id') == pins['run_id'] and record.get('cold_root') == str(cold),
                'Receipt/preflight run identity differs')
    require(preflight.get('runtime_root') == pins['runtime_root'], 'Preflight runtime root differs')
    inputs = cold / 'inputs'
    guard, config = inputs / 'serve_guarded.py', inputs / 'config.json'
    for path, key in ((guard, 'guard_sha256'), (config, 'config_sha256')):
        require(not path.is_symlink() and path.resolve().is_relative_to(cold), 'Input path escapes frozen root')
        require(sha(path) == pins[key] == preflight.get(key), 'Frozen input hash differs: ' + path.name)
    require(load(config).get('run_id') == pins['run_id'], 'Frozen config run id differs')
    expected_argv = [pins['venv'] + '/bin/python', str(guard), str(config)]
    state_path = Path(pins['runtime_root']) / 'state.json'
    require(receipt.get('argv') == expected_argv, 'Receipt argv differs from exact pinned launch')
    require(receipt.get('run_state') == str(state_path), 'Receipt state path differs')
    return {'pid': pid, 'argv': expected_argv, 'state_path': state_path, 'run_id': pins['run_id']}


def read_process(pid):
    proc = Path('/proc') / str(pid)
    stat = (proc / 'stat').read_text()
    fields = stat.rsplit(') ', 1)[1].split()
    # Remaining fields begin with state (field 3); starttime is field 22.
    require(len(fields) > 19, 'Malformed /proc stat')
    argv = [os.fsdecode(part) for part in (proc / 'cmdline').read_bytes().split(b'\0') if part]
    return {'start_ticks': int(fields[19]), 'state': fields[0], 'argv': argv}


def open_pidfd(pid):
    require(hasattr(os, 'pidfd_open') and hasattr(signal, 'pidfd_send_signal'),
            'Linux pidfd APIs required; refusing unsafe PID-only fallback')
    return os.pidfd_open(pid, 0)


def send_term(fd):
    signal.pidfd_send_signal(fd, signal.SIGTERM)


def wait_pidfd(fd, timeout):
    return bool(select.select([fd], [], [], timeout)[0])


def verify_process(process, owned):
    require(process['argv'] == owned['argv'], 'Live /proc cmdline differs from exact owned guard argv')


def verify_state(owned):
    state = load(owned['state_path'])
    require(state.get('supervisor_pid') == owned['pid'] and state.get('run_id') == owned['run_id'],
            'Run state supervisor PID/run id differs')


def stop_owned(cold, pins, timeout):
    require(math.isfinite(timeout) and 0 < timeout <= 60, 'Timeout must be finite and within (0, 60] seconds')
    owned = validate_saved(cold, pins)
    result = {'run_id': owned['run_id'], 'guard_pid': owned['pid'], 'signaled': False}
    try:
        before = read_process(owned['pid'])
    except FileNotFoundError:
        return {**result, 'status': 'already_exited'}
    if before['state'] == 'Z':
        return {**result, 'status': 'already_exited'}
    verify_process(before, owned)
    verify_state(owned)
    try:
        fd = open_pidfd(owned['pid'])
    except ProcessLookupError:
        return {**result, 'status': 'already_exited'}
    try:
        try:
            after = read_process(owned['pid'])
        except FileNotFoundError:
            return {**result, 'status': 'already_exited'}
        require(after['start_ticks'] == before['start_ticks'], 'PID identity changed during verification; refusing signal')
        verify_process(after, owned)
        verify_state(owned)
        # Recheck immutable evidence just before signaling the stable pidfd.
        require(validate_saved(cold, pins) == owned, 'Frozen launch evidence changed during verification')
        if after['state'] == 'Z':
            return {**result, 'status': 'already_exited'}
        try:
            send_term(fd)
        except ProcessLookupError:
            return {**result, 'status': 'already_exited'}
        result['signaled'] = True
        exited = wait_pidfd(fd, timeout)
        return {**result, 'status': 'guard_exited' if exited else 'guard_exit_timeout',
                'signal': 'SIGTERM', 'verified_start_ticks': before['start_ticks'],
                'note': 'Only guard was signaled; its unchanged cleanup owns engine shutdown. Inspect final state/telemetry.'}
    finally:
        os.close(fd)


def main():
    pins = load(HERE / 'pins.json')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cold-root', type=Path, default=Path(pins['cold_root']))
    parser.add_argument('--timeout', type=float, default=45)
    args = parser.parse_args()
    try:
        result = stop_owned(args.cold_root, pins, args.timeout)
        print(json.dumps(result, indent=2))
        return 1 if result['status'] == 'guard_exit_timeout' else 0
    except Exception as exc:
        print(json.dumps({'status': 'refused', 'signaled': False,
                          'error_type': type(exc).__name__, 'reason': str(exc)}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
