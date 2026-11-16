"""Bind an experiment to full source, configuration and dependency hashes."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re

parser=argparse.ArgumentParser()
parser.add_argument('--run-id',required=True)
parser.add_argument('--source-commit',required=True)
parser.add_argument('--root',type=Path,default=Path('/workspace/ripple-opt'))
args=parser.parse_args()
if not re.fullmatch(r'[a-z0-9-]+',args.run_id) or not re.fullmatch(r'[a-f0-9]{40}',args.source_commit):
    parser.error('Expected safe run ID and full Git commit')
root=args.root.resolve()
selected={root/(args.run_id+'.json'),root/'serve_guarded.py',root/'run_authenticated.py',root/'models.lock.json'}
for directory,patterns in [('bench',['*.py']),('bench-v2',['*.py']),('bench-expanded',['*.py','*.json']),
                           ('speed-bench',['*.py']),('reasoning-cases',['*.py','*.json']),
                           ('reasoning-cases-v2',['*.py','*.json']),('profile-tools',['*.py']),
                           ('long-quality',['*.py']),('long-quality-v2',['*.py']),('feature-probes',['*.py']),
                           ('sglang-candidate',['*.py','*.json','*.jinja']),
                           ('environment',['**/requirements.lock','**/requirements.in','**/freeze.txt'])]:
    for pattern in patterns:
        selected.update((root/directory).glob(pattern))
files=[]
for path in sorted(selected):
    if not path.is_file():
        raise FileNotFoundError(path)
    content=path.read_bytes()
    files.append({'path':str(path.relative_to(root)),'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest()})
result={'run_id':args.run_id,'source_git_commit':args.source_commit,
        'recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files':files,
        'scope':'Hashes deployed bytes including full benchmark helpers. Model manifest contains separately verified large-file hashes. Secrets, caches and mutable logs are intentionally excluded.'}
output=root/'runs'/args.run_id/'inputs-manifest.json'
if output.exists():
    raise FileExistsError('Input manifest already frozen: '+str(output))
output.write_text(json.dumps(result,indent=2))
print(json.dumps({'output':str(output),'file_count':len(files)}))
