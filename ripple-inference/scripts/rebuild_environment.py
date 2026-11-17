"""Restore a committed hashed lock. Never run the dependency resolver here."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--lock',type=Path,default=Path(__file__).resolve().parents[1]/'environment/requirements.lock')
parser.add_argument('--environment',type=Path,required=True)
parser.add_argument('--torch-backend',default='cu132')
parser.add_argument('--python',default='/usr/bin/python3.12')
parser.add_argument('--dry-run',action='store_true')
args=parser.parse_args()
if platform.system()!='Linux' or platform.machine()!='x86_64':
    parser.error('The tested environment is Linux x86_64; use the recorded container image.')
if not args.lock.is_file():
    parser.error('Committed requirements.lock is missing; do not resolve a replacement.')
uv=shutil.which('uv')
if not uv:
    parser.error('Install the recorded uv0.13.4 bootstrap or use the recorded image.')
version=subprocess.check_output([uv,'--version'],text=True).strip()
if version.split()[:2]!=['uv','0.13.4']:
    parser.error('Expected pinned bootstrap uv 0.13.4, got '+version)
python=args.environment/'bin/python'
if not python.exists():
    if args.dry_run:
        parser.error('Dry-run requires an existing environment.')
    subprocess.run([uv,'venv','--python',args.python,str(args.environment)],check=True)
command=[uv,'pip','sync','--python',str(python),'--require-hashes','--torch-backend',args.torch_backend,str(args.lock)]
if args.dry_run:
    command.append('--dry-run')
print(json.dumps({'lock_sha256':hashlib.sha256(args.lock.read_bytes()).hexdigest(),'command':command}),flush=True)
subprocess.run(command,check=True)
print('Restored committed dependency lock. Model bytes, host driver and kernel caches are separate artifacts.')
