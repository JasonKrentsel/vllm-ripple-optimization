"""Compact natural-reasoning progress and results; never print reasoning text."""
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
completed = set()
for path in sorted(root.glob('*/request_*/speed-result.json')):
    data = json.loads(path.read_text())
    completed.add(path.parent)
    phase = data['speed']['reasoning_inner']
    print(json.dumps({'case': path.parent.parent.name, 'lane': path.parent.name,
                      'quality': data['quality'], 'truncated': data['truncated'],
                      'completion_tokens': data['metrics']['completion_tokens'],
                      'reasoning_inner': phase,
                      'counter_errors': data['speed']['counter_errors'],
                      'eligible_before_memory': data['speed_eligible_before_memory_gate']}))
for path in sorted(root.glob('*/request_*/stream.jsonl')):
    if path.parent in completed:
        continue
    points = []
    for line in path.read_text().splitlines():
        try:
            point = json.loads(line)
        except json.JSONDecodeError:
            continue
        usage = point['event'].get('usage') or {}
        count = usage.get('completion_tokens')
        if count is not None:
            tags = [key for choice in point['event'].get('choices', []) for key in ('reasoning','reasoning_content','content','tool_calls') if (choice.get('delta') or {}).get(key)]
            points.append({'elapsed_s': point['elapsed_s'], 'completion_tokens': count, 'phases': tags})
    print(json.dumps({'case': path.parent.parent.name, 'lane': path.parent.name, 'in_progress': True,
                      'first_usage': points[0] if points else None, 'latest_usage': points[-1] if points else None,
                      'usage_points': len(points)}))
summary = root / 'summary.json'
if summary.exists():
    data = json.loads(summary.read_text())
    print(json.dumps({'complete': True, 'eligible': data['all_groups_speed_eligible'],
                      'peak_bytes': data['telemetry']['sampled_peak_gpu_memory_bytes']}))
