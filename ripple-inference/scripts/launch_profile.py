"""Launch outer Nsight -> existing memory guard -> actual inference engine.

The guard remains the direct owner of the engine, including after capture ends.
This launcher does not change or stop any existing server.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

p = argparse.ArgumentParser()
p.add_argument('config', type=Path)
p.add_argument('--granularity', choices=['graph', 'node'], required=True)
p.add_argument('--source-commit', required=True)
a = p.parse_args()
cfg = json.loads(a.config.read_text())
run_id = cfg['run_id']
if not re.fullmatch(r'profile-[a-z0-9-]+', run_id) or not re.fullmatch(r'[a-f0-9]{40}', a.source_commit):
    p.error('Expected profile run ID and full source commit')
root = Path('/workspace/ripple-opt')
if a.config.resolve() != root / (run_id + '.json'):
    p.error('Use the recorded root-level experiment config')
if (root/'runs'/run_id).exists():
    p.error('Experiment run already exists')
nsys = shutil.which('nsys')
if not nsys:
    p.error('Pinned Nsight installation is unavailable')
version = subprocess.check_output([nsys,'--version'],text=True).strip()
if '2026.1' not in version:
    p.error('Expected the verified Nsight2026.1 CLI')
profiles = root/'profiles'
profiles.mkdir(exist_ok=True)
prefix = profiles/run_id
if list(profiles.glob(run_id+'*')):
    p.error('Profile artifacts already exist; use a unique run ID')
python = str(Path(cfg['command'][0]).parent/'python')
argv = [nsys,'profile','--trace=cuda,nvtx','--sample=none','--cpuctxsw=none',
        '--cuda-graph-trace='+a.granularity,'--capture-range=cudaProfilerApi',
        '--capture-range-end=stop','--kill=none','--wait=all','--output='+str(prefix),
        python,str(root/'serve_guarded.py'),str(a.config)]
log_path = profiles/(run_id+'.launcher.log')
with log_path.open('xb') as log:
    proc = subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
record = {'run_id':run_id,'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'source_git_commit':a.source_commit,'nsys_pid':proc.pid,'nsys_version':version,'argv':argv,
          'config_sha256':hashlib.sha256(a.config.read_bytes()).hexdigest(),
          'launcher_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'trace_only':True,'speed_ranking_eligible':False,
          'lifecycle':'nsys supervises guard; guard directly owns engine and continues NVML sampling after capture stop. Stop only via stop_run.py and verify report export.'}
(profiles/(run_id+'.launcher.json')).write_text(json.dumps(record,indent=2))
print(json.dumps({'launched_not_validated':run_id,'nsys_pid':proc.pid,'log':str(log_path)}))
