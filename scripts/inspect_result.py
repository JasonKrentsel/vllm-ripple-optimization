"""Read compact experiment metrics without printing model output or secrets."""
import json
from pathlib import Path
import sys

for name in sys.argv[1:]:
    path = Path(name)
    if path.is_dir():
        path = path / 'summary.json'
    if not path.exists():
        print(json.dumps({'path': str(path), 'exists': False}))
        continue
    data = json.loads(path.read_text())
    result = {'path': str(path)}
    for key in ['mode', 'engine', 'pass', 'success_count', 'task_count', 'wall_s', 'completion_tokens', 'aggregate_completion_tokens_per_second', 'checks', 'decode_intersection_s']:
        if key in data:
            result[key] = data[key]
    telemetry = data.get('telemetry', {})
    result['peak_bytes'] = telemetry.get('sampled_peak_gpu_memory_bytes')
    result['failed_tasks'] = [task.get('id') for task in data.get('tasks', []) if not task.get('pass')]
    result['cases'] = [{key: case.get(key) for key in ['mode','status','pass','checks','server_completion_tokens','reasoning_characters']} for case in data.get('results', [])]
    print(json.dumps(result))
