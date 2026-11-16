"""Stop only the verified supervisor owned by a named experiment."""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import time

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
argv=(proc/'cmdline').read_bytes().split(b'\0')
if str(root/'serve_guarded.py').encode() not in argv or str(root/(args.run_id+'.json')).encode() not in argv:
    raise RuntimeError('PID no longer belongs to this experiment; refusing signal')
os.kill(pid,signal.SIGTERM)
for _ in range(300):
    current=json.loads(state_path.read_text())
    if current.get('exit_code') is not None:
        print(json.dumps(current))
        break
    time.sleep(.1)
else:
    raise TimeoutError('Supervisor has not confirmed shutdown; inspect before another launch')
