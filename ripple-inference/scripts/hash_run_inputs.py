"""Bind an experiment to full source, configuration and dependency hashes."""
import argparse
import datetime
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile


def collect_runtime_dependencies(root):
    """Close the source locks that serving benchmark preflights actually verify."""
    expected_hashes = {}
    checks = []
    manifests = (
        ('matrix-plan-002/source-manifest.json',
         'source_hashes_by_deployed_relative_path', 'package_file_sha256'),
        ('matrix-plan-003/source-manifest.json',
         'source_hashes_by_deployed_relative_path', 'package_file_sha256'),
        ('heldout-long-quality-v001/source-lock.json',
         'root_source_sha256', 'package_sha256'),
        ('context-sweep-v001/context-matrix-v001/source-lock.json',
         'files', None),
        ('final-validation-v001/source-lock.json', 'files', None),
        ('final-validation-v002/source-lock.json', 'files', None),
    )
    for name, root_field, package_field in manifests:
        manifest_path = root / name
        if not manifest_path.parent.exists():
            continue
        if not manifest_path.resolve(strict=True).is_relative_to(root):
            raise ValueError('Runtime manifest escapes root: ' + name)
        content = manifest_path.read_bytes()
        manifest = json.loads(content)
        count = 0
        maps = ((root_field, root), (package_field, manifest_path.parent)) if package_field else ((root_field, manifest_path.parent.parent),)
        for field, base in maps:
            entries = manifest[field]
            if not isinstance(entries, dict) or not entries:
                raise ValueError('Invalid runtime dependency map: ' + name)
            for relative, expected in entries.items():
                path_parts = PurePosixPath(relative)
                if (not relative or '\\' in relative or ':' in relative
                        or path_parts.is_absolute() or '..' in path_parts.parts
                        or path_parts.as_posix() != relative
                        or not isinstance(expected, str)
                        or not re.fullmatch(r'[a-f0-9]{64}', expected)):
                    raise ValueError('Invalid runtime dependency: ' + str(relative))
                path = base / relative
                resolved = path.resolve(strict=True)
                if not resolved.is_relative_to(root) or not resolved.is_file():
                    raise ValueError('Runtime dependency escapes root: ' + relative)
                if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                    raise ValueError('Runtime dependency hash mismatch: ' + relative)
                if expected_hashes.get(path, expected) != expected:
                    raise ValueError('Conflicting runtime dependency: ' + relative)
                expected_hashes[path] = expected
                count += 1
        expected_hashes[manifest_path] = hashlib.sha256(content).hexdigest()
        checks.append({'manifest': name, 'references_verified': count,
                       'sha256': hashlib.sha256(content).hexdigest()})
    return expected_hashes, checks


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
for name in ('reset_owned_prefix.py', 'snapshot_evidence.py', 'stop_run.py', 'launch_profile.py', 'run_context_matrix.py',
             'run_coding_budget16384.py', 'run_context_headroom.py', 'prepared-coding-short-c1-cap16384.json'):
    selected.update(root.glob(name))
for directory,patterns in [('bench',['*.py']),('bench-v2',['*.py']),('bench-v3-r2',['*.py','origin-manifest.json']),('bench-expanded',['*.py','*.json']),
                           ('bench-v3-r3-while',['*.py','*.json','README.md','.gitattributes']),
                           ('bench-v3-r4-isinstance',['*.py','*.json','README.md','.gitattributes']),
                           ('context-sweep-v001',['**/*.py','**/*.json','**/*.md','**/.gitattributes']),
                           ('prepared/context-matrix-v001',['**/*.json']),
                           ('prepared/context-headroom-v001',['**/*.json']),
                           ('final-validation-v001',['*.py','*.json','*.md']),
                           ('final-validation-v002',['*.py','*.json','*.md']),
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
dependencies, dependency_checks = collect_runtime_dependencies(root)
selected.update(dependencies)
files=[]
buffer=io.BytesIO()
with tarfile.open(fileobj=buffer,mode='w',format=tarfile.PAX_FORMAT) as archive:
    for path in sorted(selected):
        if not path.is_file():
            raise FileNotFoundError(path)
        content=path.read_bytes()
        if path in dependencies and hashlib.sha256(content).hexdigest() != dependencies[path]:
            raise ValueError('Runtime dependency changed while collecting: '+str(path))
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
        'runtime_dependency_checks':dependency_checks,
        'source_snapshot':{'path':snapshot.name,'bytes':len(snapshot_bytes),'sha256':hashlib.sha256(snapshot_bytes).hexdigest(),
                           'purpose':'Exact deployed bytes, preserving line endings independently of Git checkout normalization.'},
        'scope':'Hashes deployed bytes including full benchmark helpers. Model manifest contains separately verified large-file hashes. Secrets, caches and mutable logs are intentionally excluded.'}
with output.open('x') as stream:
    stream.write(json.dumps(result,indent=2))
print(json.dumps({'output':str(output),'file_count':len(files)}))
