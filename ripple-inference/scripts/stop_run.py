"""Stop only the verified supervisor owned by a named experiment."""
import argparse
import json
import os
from pathlib import Path
import re
import signal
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


parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('run_id')
args=parser.parse_args()
if not re.fullmatch(r'[a-z0-9-]+',args.run_id):
    parser.error('Invalid run ID')
root=Path('/workspace/ripple-opt')
state_path=root/'runs'/args.run_id/'state.json'
state=json.loads(state_path.read_text())
pid=state['supervisor_pid']
proc=Path('/proc')/str(pid)
if not proc.exists():
    print('Supervisor already exited')
    raise SystemExit(0)
validate_owned_supervisor(root, args.run_id, state)
os.kill(pid,signal.SIGTERM)
for _ in range(300):
    current=json.loads(state_path.read_text())
    if current.get('exit_code') is not None:
        print(json.dumps(current))
        break
    time.sleep(.1)
else:
    raise TimeoutError('Supervisor has not confirmed shutdown; inspect before another launch')
