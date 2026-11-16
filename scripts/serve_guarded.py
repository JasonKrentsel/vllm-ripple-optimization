"""Launch an owned experiment, record whole-GPU telemetry and stop on budget violation.

The sampled guard is a fail-stop safeguard, not a hardware allocation limit.
All experiments also need conservative engine allocation settings and stress tests.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import time
import urllib.request
import pynvml

parser = argparse.ArgumentParser()
parser.add_argument('config')
args = parser.parse_args()
cfg = json.loads(Path(args.config).read_text())
root = Path('/workspace/ripple-opt')
run = root / 'runs' / cfg['run_id']
run.mkdir(parents=True, exist_ok=False)
(run/'config.json').write_text(json.dumps(cfg,indent=2))
keypath = root/'secrets/api.key'
keypath.parent.mkdir(exist_ok=True,mode=0o700)
if not keypath.exists():
    keypath.write_text(secrets.token_hex(32))
keypath.chmod(0o600)
key = keypath.read_text().strip()
env = {**os.environ, 'VLLM_API_KEY':key, 'VLLM_NO_USAGE_STATS':'1',
       'HF_HUB_OFFLINE':'1', 'HF_HOME':'/workspace/huggingface',
       'VLLM_CACHE_ROOT':'/workspace/ripple-opt/cache/vllm',
       'PYTHONUNBUFFERED':'1', **cfg.get('env',{})}
# An absolute venv executable does not activate that environment's PATH.
# FlashInfer discovers ninja via PATH, even when its Python package imports.
env['PATH'] = str(Path(cfg['command'][0]).parent) + os.pathsep + env.get('PATH','')
state={'run_id':cfg['run_id'],'phase':'starting','started_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
       'supervisor_pid':os.getpid(),'sampled_peak_gpu_memory_bytes':0,'memory_limit_bytes':cfg['memory_limit_bytes']}
def save():
    tmp=run/'state.tmp'
    tmp.write_text(json.dumps(state,indent=2))
    tmp.replace(run/'state.json')
    print(json.dumps(state),flush=True)

proc=None
def stop(signum=None,frame=None):
    if proc and proc.poll() is None:
        os.killpg(proc.pid,signal.SIGTERM)
        try: proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGKILL)
            proc.wait(timeout=10)
signal.signal(signal.SIGTERM,stop)
signal.signal(signal.SIGINT,stop)
pynvml.nvmlInit()
handle=pynvml.nvmlDeviceGetHandleByIndex(0)
initial=pynvml.nvmlDeviceGetMemoryInfo(handle).used
if initial > 1024**3:
    raise RuntimeError(f'GPU is not idle: {initial} bytes already allocated; inspect before starting')
try:
    with (run/'server.log').open('w') as log, (run/'gpu-telemetry.jsonl').open('w') as telemetry:
        proc=subprocess.Popen(cfg['command'],stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,env=env,start_new_session=True)
        state['server_pid']=proc.pid
        save()
        start=time.monotonic()
        next_health=start
        next_save=start+5
        ready=False
        while proc.poll() is None:
            now=time.monotonic()
            memory=pynvml.nvmlDeviceGetMemoryInfo(handle)
            util=pynvml.nvmlDeviceGetUtilizationRates(handle)
            sample={'t_monotonic':now,'unix_time':time.time(),'used_bytes':memory.used,'gpu_util_pct':util.gpu}
            telemetry.write(json.dumps(sample)+'\n')
            state['sampled_peak_gpu_memory_bytes']=max(state['sampled_peak_gpu_memory_bytes'],memory.used)
            if memory.used > cfg['memory_limit_bytes']:
                state.update(phase='memory_limit_exceeded',violation=sample)
                save()
                stop()
                break
            if now-start > cfg.get('max_runtime_seconds',10800):
                state['phase']='runtime_limit_reached'
                stop()
                break
            if not ready and now-start > cfg.get('startup_timeout_seconds',1200):
                state['phase']='startup_timeout'
                stop()
                break
            if not ready and now>=next_health:
                try:
                    request=urllib.request.Request(cfg['base_url']+'/v1/models',headers={'Authorization':'Bearer '+key})
                    with urllib.request.urlopen(request,timeout=1) as response:
                        models=json.load(response)
                    ready=True
                    state.update(phase='ready',ready_after_seconds=now-start,models=models)
                    save()
                except Exception:
                    pass
                next_health=now+2
            if now>=next_save:
                telemetry.flush()
                save()
                next_save=now+10
            time.sleep(0.1)
        state['exit_code']=proc.wait()
        if state['phase'] in ('starting','ready'):
            state['phase']='server_exited'
        save()
finally:
    stop()
    pynvml.nvmlShutdown()
