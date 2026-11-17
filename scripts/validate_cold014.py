"""Finish capability/capacity checks after the owned cold baseline becomes ready."""
import hashlib
import json
from pathlib import Path
import subprocess
import time

root = Path('/workspace/ripple-opt')
run = root/'runs/cold-vllm-baseline-014'
record = {'driver_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'steps': []}
path = run/'cold-validation-driver-result.json'
if path.exists():
    raise FileExistsError(path)
deadline = time.monotonic() + 1200
while True:
    state = json.loads((run/'state.json').read_text())
    if state['phase'] == 'ready':
        break
    if state['phase'] != 'starting' or time.monotonic() >= deadline:
        raise RuntimeError('Cold baseline did not become ready: '+state['phase'])
    time.sleep(2)
python = str(root/'venvs/vllm-offline-check-001/bin/python')
common = ['--engine','vllm','--base-url','http://127.0.0.1:8000','--model','ripple',
          '--api-key-env','VLLM_API_KEY','--tokenizer','/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4']
commands = [
    ('smoke', [python,str(root/'run_authenticated.py'),python,str(root/'bench-v2/ripple_bench.py'),'smoke',*common,'--max-tokens','512','--output',str(run/'smoke')]),
    ('capacity', [python,str(root/'run_authenticated.py'),python,str(root/'bench-v2/ripple_bench.py'),'capacity',*common,'--concurrency','2','--context-tokens','131072','--max-tokens','2048','--output',str(run/'capacity')]),
    ('capacity-audit', [python,str(root/'bench-v2/capacity_evidence.py'),str(run/'capacity')]),
]
for name, command in commands:
    with (run/(name+'-client.log')).open('x') as log:
        started = time.time()
        process = subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=False)
    record['steps'].append({'name':name,'argv':command,'returncode':process.returncode,'started_unix':started,'finished_unix':time.time()})
    path.write_text(json.dumps(record,indent=2))
    print(json.dumps({'step':name,'returncode':process.returncode}),flush=True)
    if process.returncode:
        raise SystemExit(process.returncode)
