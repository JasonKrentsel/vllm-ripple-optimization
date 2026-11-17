"""Bind an experiment to full source, configuration and dependency hashes."""
import argparse
import datetime
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile

parser=argparse.ArgumentParser()
parser.add_argument('--run-id',required=True)
parser.add_argument('--source-commit',required=True)
parser.add_argument('--snapshot-label', help='New complete snapshot; never replaces the initial snapshot')
parser.add_argument('--root',type=Path,default=Path('/workspace/ripple-opt'))
args=parser.parse_args()
if not re.fullmatch(r'[a-z0-9-]+',args.run_id) or not re.fullmatch(r'[a-f0-9]{40}',args.source_commit):
    parser.error('Expected safe run ID and full Git commit')
if args.snapshot_label and not re.fullmatch(r'[a-z0-9-]+',args.snapshot_label):
    parser.error('Expected safe snapshot label')
root=args.root.resolve()
suffix='.'+args.snapshot_label if args.snapshot_label else ''
output=root/'runs'/args.run_id/('inputs-manifest'+suffix+'.json')
snapshot=output.with_name('inputs-snapshot'+suffix+'.tar')
if output.exists() or snapshot.exists():
    raise FileExistsError('Inputs already frozen for '+args.run_id)
selected={root/(args.run_id+'.json'),root/'serve_guarded.py',root/'run_authenticated.py',root/'models.lock.json',root/'hash_run_inputs.py'}
for name in ('reset_owned_prefix.py', 'snapshot_evidence.py', 'stop_run.py', 'launch_profile.py'):
    selected.update(root.glob(name))
for directory,patterns in [('bench',['*.py']),('bench-v2',['*.py']),('bench-v3-r2',['*.py','origin-manifest.json']),('bench-expanded',['*.py','*.json']),
                           ('speed-bench',['*.py']),('reasoning-cases',['*.py','*.json']),
                           ('reasoning-cases-v2',['*.py','*.json']),('profile-tools',['*.py','*.json']),
                           ('long-quality',['*.py']),('long-quality-v2',['*.py']),('feature-probes',['*.py']),
                           ('plugins',['**/*.py','**/*.json','**/*.dist-info/METADATA','**/*.dist-info/entry_points.txt']),
                           ('resume-analysis-v001',['*.py','package-manifest.json']),
                           ('heldout-long-quality-v001',['*.py','*.json']),
                           ('prepared/heldout-long-quality-v001',['**/*.json']),
                           ('sglang-draft-fp8-001',['**/*.py','**/*.json','**/*.jinja']),
                           ('sglang-prefix-candidates-v001',['**/*.py','**/*.json','**/*.jinja']),
                           ('matrix-plan-002',['*.py','*.json','*.sh']),
                           ('prepared/matrix-plan-002',['**/*.json']),
                           ('matrix-plan-003',['*.py','*.json','*.sh']),
                           ('prepared/matrix-plan-003',['**/*.json']),
                           ('cold-serving-launch-v001',['*.py','*.json']),
                           ('cache-control-v001',['*.py','*.json']),
                           ('cache-control-v002',['*.py','*.json']),
                           ('sglang-profile-001',['**/*.py','**/*.json','**/*.jinja']),
                           ('sglang-candidate',['*.py','*.json','*.jinja']),
                           ('environment',['**/requirements.lock','**/requirements.in','**/freeze.txt'])]:
    for pattern in patterns:
        selected.update((root/directory).glob(pattern))
files=[]
buffer=io.BytesIO()
with tarfile.open(fileobj=buffer,mode='w',format=tarfile.PAX_FORMAT) as archive:
    for path in sorted(selected):
        if not path.is_file():
            raise FileNotFoundError(path)
        content=path.read_bytes()
        relative=path.relative_to(root).as_posix()
        files.append({'path':relative,'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest()})
        entry=tarfile.TarInfo(relative)
        entry.size=len(content)
        entry.mode=0o644
        entry.mtime=0
        archive.addfile(entry,io.BytesIO(content))
snapshot_bytes=buffer.getvalue()
with snapshot.open('xb') as stream:
    stream.write(snapshot_bytes)
result={'run_id':args.run_id,'source_git_commit':args.source_commit,
        'snapshot_label':args.snapshot_label,'snapshot_kind':'complete-input-snapshot',
        'recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files':files,
        'source_snapshot':{'path':snapshot.name,'bytes':len(snapshot_bytes),'sha256':hashlib.sha256(snapshot_bytes).hexdigest(),
                           'purpose':'Exact deployed bytes, preserving line endings independently of Git checkout normalization.'},
        'scope':'Hashes deployed bytes including full benchmark helpers. Model manifest contains separately verified large-file hashes. Secrets, caches and mutable logs are intentionally excluded.'}
with output.open('x') as stream:
    stream.write(json.dumps(result,indent=2))
print(json.dumps({'output':str(output),'file_count':len(files)}))
