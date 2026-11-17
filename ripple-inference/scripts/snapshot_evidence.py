"""Preserve complete metrics/log and process identity for an owned experiment."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import urllib.request

p = argparse.ArgumentParser()
p.add_argument('run_id')
p.add_argument('--label', required=True)
a = p.parse_args()
if not all(re.fullmatch(r'[a-z0-9-]+', x) for x in (a.run_id,a.label)):
    p.error('Unsafe run ID or label')
root = Path('/workspace/ripple-opt')
run = root / 'runs' / a.run_id
state = json.loads((run/'state.json').read_text())
cfg = json.loads((run/'config.json').read_text())
out = run / ('evidence-' + a.label)
out.mkdir(exist_ok=False)
key = (root/'secrets/api.key').read_text().strip()
req = urllib.request.Request(cfg['base_url']+'/metrics',headers={'Authorization':'Bearer '+key})
with urllib.request.urlopen(req,timeout=15) as response:
    metrics = response.read()
(out/'metrics.txt').write_bytes(metrics)
log = (run/'server.log').read_bytes()
(out/'server.log').write_bytes(log)
processes = {}
for path in Path('/proc').glob('[0-9]*'):
    try:
        raw = (path/'stat').read_text()
        rest = raw[raw.rfind(')')+2:].split()
        processes[int(path.name)] = {'pid':int(path.name),'parent_pid':int(rest[1]),
            'start_clock_ticks':int(rest[19]),'name':(path/'comm').read_text().strip(),
            'cmdline_sha256':hashlib.sha256((path/'cmdline').read_bytes()).hexdigest()}
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        pass
owned={state['supervisor_pid']}
while True:
    expanded=owned|{pid for pid,value in processes.items() if value['parent_pid'] in owned}
    if expanded==owned:
        break
    owned=expanded
patterns=['KV cache pool is full','Retract requests','Testing retraction','#retracted_reqs',
          'retract_decode: aborted','Retraction host KV pool exhausted']
text=log.decode(errors='replace')
report={'run_id':a.run_id,'recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'state':state,'processes':[processes[pid] for pid in sorted(owned) if pid in processes],
        'files':{name:{'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
                 for name,data in [('metrics.txt',metrics),('server.log',log)]},
        'retraction_warning_counts':{pattern:text.count(pattern) for pattern in patterns},
        'retraction_metric_lines':[line for line in metrics.decode().splitlines()
                                   if 'num_retracted_requests' in line],
        'scope':'Snapshot, not retroactive proof of a starting full scrape. Complete log bytes through capture and current process identities are preserved. No credentials are included.'}
(out/'snapshot.json').write_text(json.dumps(report,indent=2))
print(json.dumps({'output':str(out),'warning_counts':report['retraction_warning_counts'],
                  'retraction_metric_lines':report['retraction_metric_lines']}))
