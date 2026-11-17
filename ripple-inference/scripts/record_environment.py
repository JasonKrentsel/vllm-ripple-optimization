"""Record nonsecret package/toolchain provenance without initializing CUDA."""
import argparse
import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()

def command(argv):
    try:
        result=subprocess.run(argv,capture_output=True,text=True,timeout=30)
        return {'argv':argv,'returncode':result.returncode,'output':(result.stdout+result.stderr)[:12000]}
    except Exception as error:
        return {'argv':argv,'error':repr(error)}

records=[]
for dist in importlib.metadata.distributions():
    item={'name':dist.metadata['Name'],'version':dist.version}
    for filename in ('WHEEL','RECORD','METADATA','direct_url.json'):
        content=dist.read_text(filename)
        if content is not None:
            item[filename+'_sha256']=hashlib.sha256(content.encode()).hexdigest()
            if filename in ('WHEEL','direct_url.json'):
                item[filename]=content
    records.append(item)
allowed_env=('PATH','CUDA_HOME','CUDA_PATH','LD_LIBRARY_PATH','TORCH_CUDA_ARCH_LIST',
             'FLASHINFER_CUDA_ARCH_LIST','CC','CXX','CUDACXX','OMP_NUM_THREADS')
tool_commands=[['uv','--version'],['ninja','--version'],['/usr/local/cuda/bin/nvcc','--version'],
               ['/usr/local/cuda/bin/ptxas','--version'],['gcc','--version'],['g++','--version'],
               ['ldd','--version'],['nvidia-smi','--query-gpu=name,uuid,driver_version,memory.total,power.limit,clocks.max.sm,clocks.max.memory','--format=csv,noheader']]
result={'recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'python':sys.version,'executable':sys.executable,'platform':platform.platform(),
        'os_release':Path('/etc/os-release').read_text(),
        'environment':{key:os.environ[key] for key in allowed_env if key in os.environ},
        'tool_paths':{name:shutil.which(name) for name in ('uv','ninja','nvcc','ptxas','gcc','g++')},
        'tools':[command(argv) for argv in tool_commands],
        'distributions':sorted(records,key=lambda item:item['name'].lower()),
        'artifact_limit':'Installed RECORD hashes identify extracted files; these are not archived wheel bytes.'}
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(result,indent=2))
print(json.dumps({'output':str(args.output),'distributions':len(records),'python':sys.version.split()[0]}))
