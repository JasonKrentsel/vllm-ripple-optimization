"""Summarize this same-Pod-B pair, preserving both original and supplemental gates."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PINS = {'original': ('research/context-comparison-v001/compare_context.py', '8d17b294cd3f5292e4deea454e8d5f26b50a1e6155c5aa008bbc83cbcccba624'),
        'headroom': ('research/context-headroom-comparison-v001/compare_headroom.py', '3443df94acd82038dab7c907974b33fb21843846d39582c0663f51cfd73e4b03'),
        'supplement': ('research/evaluator-isinstance-v001/revalidate.py', '7135c473a24b0a7ac119062b089a5440b8daf95564a7cde78e2fd3c3600c8bfd')}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def load(name):
    relative, digest = PINS[name]; path = ROOT / relative
    if sha(path) != digest:
        raise ValueError('Reviewed reader changed')
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location('b_pair_' + name, path)
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result


def supplemented_pair(row, entries, records, evaluator, binder):
    """No timing calculation: reuse the frozen comparator's observed ratio."""
    issues = []
    pair = row.get('comparison', {})
    if (row.get('comparison_error') or row.get('global_comparison_issues') != []
            or row.get('model_identity', {}).get('passed') is not True):
        issues.append('Frozen paired source/model controls unavailable')
    requests = pair.get('requests', [])
    identity = row.get('identity', [])
    if (not requests or len(identity) != len(requests) or not all(x.get('actual_request_bytes') is True for x in identity)
            or any(x.get('comparison_issues') != [] or x.get('payload_difference_keys') != [] for x in requests)):
        issues.append('Exact paired request controls unavailable')
    for side, key in (('a', 'b005'), ('b', 'b006')):
        stage = row[side]
        if row['id'].startswith('meaningful-coding-'):
            entry = entries.get(key)
            if not entry or entry.get('original_stage_evidence') != stage:
                issues.append(key + ' supplemental stage identity differs')
                continue
            recomputed = evaluator.supplement_gate(stage, records[key], binder)
            if recomputed != entry.get('supplemental_semantic_qualification') or recomputed['pass'] is not True:
                issues.append(key + ' supplemental coding gate failed')
        elif stage.get('qualified') is not True:
            issues.append(key + ' unchanged general gate failed')
    ratio = pair.get('observed_aggregate_phase_ratio_b_over_a')
    if not binder.finite(ratio, True):
        issues.append('Frozen observed aggregate ratio unavailable')
    return {'eligible': not issues, 'issues': issues, 'ratio_b_over_a': ratio if not issues else None,
            'scope': 'Separate isinstance semantic supplement; original paired qualification is retained.'}


def main():
    parser = argparse.ArgumentParser()
    for name in ('supplement', 'cache-helper', 'model-manifest', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Preserve existing summary')
    readers = {name: load(name) for name in PINS}
    modules = readers['original'].readers(args.cache_helper)
    supplement = read(args.supplement)
    if supplement['analysis_sha256'] != PINS['supplement'][1] or supplement['worker_sha256'] != readers['supplement'].NEW_WORKER_SHA:
        raise ValueError('Supplemental evaluator identity differs')
    result = {'scope': 'Same Pod B only. Original4096 and fixed selected16384 conditions stay separate. No automatic promotion.',
              'source_sha256': sha(__file__), 'input_sha256': {'supplement': sha(args.supplement)}, 'conditions': {}}
    for condition in ('original', 'headroom'):
        path = HERE / condition / 'report.json'; report = read(path)
        if report['pair'] != 'b005-b006' or report['source_sha256'] != PINS[condition][1] or not all(b['pass'] for b in report['bindings']):
            raise ValueError('Reviewed same-pod report identity differs')
        result['input_sha256'][condition] = sha(path)
        rows = []
        for row in report['groups']:
            entries = {g['run']: g for g in supplement['groups'] if g['condition'] == condition and g['group'] == row['id']}
            records = {key: [s for s in supplement['slots'] if s['run'] == key and s['condition'] == condition and s['group'] == row['id']] for key in ('b005', 'b006')}
            gate = supplemented_pair(row, entries, records, readers['supplement'], modules['binder'])
            sides = {}
            for side in ('a', 'b'):
                stage = row[side]
                sides[side] = {'original_qualified': stage['qualified'], 'aggregate': stage.get('aggregate'), 'overlap': stage.get('overlap'),
                               'lanes': [{k: req.get(k) for k in ('completion_tokens', 'prompt_tokens', 'quality', 'finish_reason', 'primary_full', 'primary_first512',
                                         'secondary_reasoning', 'ttft_s', 'speculation', 'hashes')} for req in stage.get('requests', [])]}
            rows.append({'id': row['id'], 'original_qualified': row['qualified'], 'original_ratio_b_over_a': row['qualified_aggregate_ratio_b_over_a'],
                         'isinstance_supplement': gate, 'identity': row.get('identity'), **sides})
        result['conditions'][condition] = {'original_qualified_pairs': report['qualified_group_count'],
            'supplemental_qualified_pairs': sum(row['isinstance_supplement']['eligible'] for row in rows),
            'guard_peak_bytes': [b['guard_peak_bytes'] for b in report['bindings']], 'rows': rows}
    original = read(HERE / 'original/report.json')
    roots = [Path(path) for path in original['runs']]
    utilities = [root / 'coding-short-c1-cap16384' for root in roots]
    comparison = modules['comparator'].compare(*utilities, server_inputs_a=roots[0] / 'inputs-manifest.json',
        server_inputs_b=roots[1] / 'inputs-manifest.json', model_manifest=args.model_manifest)
    utility = {'scope': 'Separate older utility80-case task at16384 cap. Descriptive strict phase evidence; not part of context or isinstance cohorts.', 'lanes': []}
    for directory in utilities:
        current = modules['comparator'].load_run(directory); group = next(iter(current['planned']))
        lane = modules['comparator'].request_evidence(current, group, 0, 1024)
        request_dir = directory / group / 'request_0'; response = read(request_dir / 'response.json'); request = read(request_dir / 'request.json')
        strict = modules['strict'].analyze_stream(request_dir / 'stream.jsonl', response['metrics']['completion_tokens'], 512, request['max_tokens'])
        utility['lanes'].append({'run': directory.parent.name, 'strict_binding': modules['binder'].find_strict(directory),
            'quality': lane['quality'], 'completion_tokens': lane['completion_tokens'], 'primary': lane['primary_full'],
            'reasoning_inner': strict['reasoning_inner'], 'reconciled': strict['final_usage_reconciled'], 'counter_errors': strict['counter_errors'],
            'whole_request_speculation': lane['speculation'], 'memory': modules['comparator'].run_memory(current),
            'request_sha256': sha(request_dir / 'request.json'), 'response_sha256': sha(request_dir / 'response.json'), 'stream_sha256': sha(request_dir / 'stream.jsonl')})
    utility['exact_request_bytes_equal'] = len({lane['request_sha256'] for lane in utility['lanes']}) == 1
    utility['frozen_comparison_status'] = comparison['pairs'][0]['comparison_status']
    utility['global_comparison_issues'] = comparison['global_comparison_issues']
    result['utility'] = utility
    args.output.mkdir(parents=True)
    (args.output / 'summary.json').write_bytes((json.dumps(result, indent=2, allow_nan=False) + '\n').encode())
    print(json.dumps({name: {k: value[k] for k in ('original_qualified_pairs', 'supplemental_qualified_pairs')} for name, value in result['conditions'].items()}))


if __name__ == '__main__':
    main()
