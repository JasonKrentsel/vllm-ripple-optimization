"""INITIAL RESOLUTION ONLY. Historical rebuilds must use rebuild_environment.py."""
import datetime
import email
import hashlib
import json
import os
from pathlib import Path
import subprocess
import urllib.request
import zipfile

ROOT = Path('/workspace/ripple-opt')
ENV = ROOT / 'venvs/vllm-cu132-2deea9af9'
ART = ROOT / 'environment/vllm-cu132-2deea9af9'
WHEEL_URL = 'https://wheels.vllm.ai/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm-0.34.0rc1.dev643%2Bg2deea9af9-cp38-abi3-manylinux_2_28_x86_64.whl'
SHA = '2deea9af98f5d26334fa98cde44df2db4a09ba72'
EXPECTED_WHEEL_SHA256 = '8e4e78e2a16b790ac7d7a966cc43184b46f1ddccd153c9c4815a9ecf10c4d73b'
ART.mkdir(parents=True, exist_ok=True)
state = {'vllm_source_commit': SHA, 'wheel_url': WHEEL_URL,
         'environment': str(ENV), 'started_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}

def status(phase, **extra):
    state.update(phase=phase, **extra)
    (ART / 'state.json').write_text(json.dumps(state, indent=2))
    print(json.dumps({'phase': phase, **extra}), flush=True)

def command(args, timeout=1200):
    print('COMMAND', json.dumps(args), flush=True)
    subprocess.run(args, check=True, timeout=timeout, env={**os.environ, 'UV_CACHE_DIR': '/workspace/ripple-opt/uv-cache'})

try:
    status('downloading_wheel')
    wheel = ART / urllib.parse.unquote(WHEEL_URL.rsplit('/',1)[1])
    if not wheel.exists():
        with urllib.request.urlopen(WHEEL_URL, timeout=120) as response, wheel.with_suffix('.partial').open('wb') as out:
            while chunk := response.read(8 * 1024 * 1024):
                out.write(chunk)
        wheel.with_suffix('.partial').replace(wheel)
    digest = hashlib.file_digest(wheel.open('rb'), 'sha256').hexdigest()
    if digest != EXPECTED_WHEEL_SHA256:
        raise RuntimeError('Immutable wheel bytes do not match the recorded SHA256')
    with zipfile.ZipFile(wheel) as archive:
        meta_name = next(n for n in archive.namelist() if n.endswith('.dist-info/METADATA'))
        metadata_text = archive.read(meta_name).decode()
    (ART / 'wheel-METADATA.txt').write_text(metadata_text)
    metadata = email.message_from_string(metadata_text)
    status('wheel_verified', wheel_sha256=digest, version=metadata['Version'], wheel_bytes=wheel.stat().st_size)
    print('REQUIRES', json.dumps(metadata.get_all('Requires-Dist')), flush=True)
    (ART / 'requirements.in').write_text('vllm @ ' + WHEEL_URL + '#sha256=' + digest + '\n')
    if not (ENV / 'bin/python').exists():
        command(['uv', 'venv', '--python', '/usr/bin/python3.12', str(ENV)], timeout=60)
    status('resolving_hashed_lock')
    command(['uv','pip','compile',str(ART/'requirements.in'),'--python',str(ENV/'bin/python'),
             '--torch-backend','cu132','--generate-hashes','--only-binary',':all:',
             '--output-file',str(ART/'requirements.lock')])
    status('installing')
    command(['uv','pip','sync','--python',str(ENV/'bin/python'),'--require-hashes',
             '--torch-backend','cu132',str(ART/'requirements.lock')])
    with (ART/'freeze.txt').open('w') as out:
        subprocess.run(['uv','pip','freeze','--python',str(ENV/'bin/python')],check=True,stdout=out)
    status('checking_imports')
    code = "import torch, vllm, json; print(json.dumps({'vllm':vllm.__version__,'torch':torch.__version__,'cuda':torch.version.cuda,'gpu':torch.cuda.get_device_name(0),'capability':torch.cuda.get_device_capability(0)})); assert torch.cuda.is_available()"
    command([str(ENV/'bin/python'),'-c',code], timeout=180)
    status('complete')
except Exception as error:
    status('failed', error=repr(error))
    raise
