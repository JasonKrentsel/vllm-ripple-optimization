"""Resolve and install the vendor-compatible SGLang environment once, with hashes."""
import datetime
import json
import os
from pathlib import Path
import subprocess

ROOT = Path('/workspace/ripple-opt')
ENV = ROOT/'venvs/sglang-0.5.19-cu130'
ART = ROOT/'environment/sglang-0.5.19-cu130'
ART.mkdir(parents=True, exist_ok=True)
state = {'source_commit':'0bcd822377da7b5718e674eaf9c870d349424dd1',
         'environment':str(ENV), 'started_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}

def phase(value, **extra):
    state.update(phase=value, **extra)
    (ART/'state.json').write_text(json.dumps(state,indent=2))
    print(json.dumps(state),flush=True)

def run(args, timeout=1200):
    print('COMMAND',json.dumps(args),flush=True)
    subprocess.run(args,check=True,timeout=timeout,env={**os.environ,'UV_CACHE_DIR':str(ROOT/'uv-cache')})

try:
    requirements='sglang==0.5.19\ntorch==2.13.0+cu130\ntransformers==5.12.1\nflashinfer-python==0.6.18\nninja==1.13.2\nnest_asyncio==1.6.0\nnvidia-ml-py==13.615.71\n'
    (ART/'requirements.in').write_text(requirements)
    # NVIDIA publishes this pinned wheel on its own index; PyPI holds only a stub sdist.
    with (ART/'requirements.in').open('a') as out:
        out.write('cuda-tile @ https://pypi.nvidia.com/cuda-tile/cuda_tile-1.6.0rc5-cp312-cp312-manylinux2014_x86_64.whl#sha256=b74c20348210d2182cd998a0ecb60c518989a79b28592d72eb8294b38ddb93d7\n')
    if not (ENV/'bin/python').exists():
        run(['uv','venv','--python','/usr/bin/python3.12',str(ENV)],60)
    phase('resolving')
    run(['uv','pip','compile',str(ART/'requirements.in'),'--python',str(ENV/'bin/python'),
         '--torch-backend','cu130','--generate-hashes','--only-binary',':all:',
         '--output-file',str(ART/'requirements.lock')])
    phase('installing')
    run(['uv','pip','sync','--python',str(ENV/'bin/python'),'--require-hashes',
         '--torch-backend','cu130',str(ART/'requirements.lock')])
    with (ART/'freeze.txt').open('w') as out:
        subprocess.run(['uv','pip','freeze','--python',str(ENV/'bin/python')],check=True,stdout=out)
    phase('complete')
except Exception as error:
    phase('failed',error=repr(error))
    raise
