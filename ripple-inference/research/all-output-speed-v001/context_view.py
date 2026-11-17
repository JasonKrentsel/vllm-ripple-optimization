"""Answer grades are annotations; preserve source and measurement qualification."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
READERS = {'original': ('context-comparison-v001/compare_context.py', '8d17b294cd3f5292e4deea454e8d5f26b50a1e6155c5aa008bbc83cbcccba624'),
           'headroom': ('context-headroom-comparison-v001/compare_headroom.py', '3443df94acd82038dab7c907974b33fb21843846d39582c0663f51cfd73e4b03')}
ANNOTATION_ERRORS = {'Strict group is not literally eligible', 'Strict lane eligibility, reconciliation, errors or phase contradicts pass'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def load(name):
    relative, digest = READERS[name]; path = ROOT / 'research' / relative
    if sha(path) != digest:
        raise ValueError('Frozen reader changed')
    spec = importlib.util.spec_from_file_location('all_output_' + name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def output_gate(stage, transport, binder):
    """Grades/EOS caps no longer gate TPS; all other evidence remains required."""
    errors = []
    def require(value, message):
        if not value:
            errors.append(message)
    requests = stage.get('requests', [])
    require(bool(requests) and len(requests) == len(transport), 'Complete lane coverage required')
    require(not stage.get('errors'), 'Stage source/control evidence failed')
    require(stage.get('memory', {}).get('pass') is True, 'Strict memory evidence required')
    require(stage.get('telemetry', {}).get('no_observed_preemptions_or_retractions') is True, 'Interruption evidence required')
    cache = stage.get('cache', {})
    require(cache.get('pass') is True and cache.get('benchmark_returncode') in (0, 1)
            and cache.get('strict_returncode') in (0, 1), 'Owned cache/process controls failed')
    annotation_loss = any(r.get('quality', {}).get('pass') is not True or r.get('finish_reason') == 'length' for r in requests)
    require(stage.get('qualified') is True or annotation_loss, 'Unexplained original qualification failure')
    strict = stage.get('strict', {})
    require(set(strict.get('errors', ['missing'])) <= ANNOTATION_ERRORS, 'Strict source binding failed')
    groups = strict.get('groups', [])
    require(len(groups) == 1 and groups[0].get('id') == stage.get('group'), 'Strict group identity failed')
    lanes = groups[0].get('requests', []) if len(groups) == 1 else []
    require(len(lanes) == len(requests) and [r.get('lane') for r in lanes] == list(range(len(requests))), 'Strict lane coverage failed')
    for lane in lanes:
        rate = lane.get('measured_phase', {})
        require(type(lane.get('strict_accounting_eligible')) is bool and lane.get('errors') == []
                and lane.get('final_usage_reconciled') is True and lane.get('phase') == 'post_first_burst', 'Strict accounting/phase failed')
        require(rate.get('available') is True and rate.get('fixed_window_complete') is True
                and binder.finite(rate.get('tokens_per_second'), True), 'Strict phase coverage failed')
    for request, complete in zip(requests, transport):
        require(complete is True and request.get('finish_reason') in ('stop', 'length'), 'Terminal transport evidence required')
        require(not request.get('artifact_issues') and request.get('forced_length') is False, 'Request source/forced-length gate failed')
        require(request.get('context_count_pass') is True and request.get('controller_time_scope_pass') is True
                and request.get('strict_final_reconciled') is True and request.get('strict_counter_errors') == [], 'Context/time/final-usage evidence failed')
        require(binder.valid_phase(request) and request.get('primary_first512', {}).get('available') is True, 'Measured interval/512 coverage failed')
    aggregate = stage.get('aggregate', {})
    require(aggregate.get('available') is True and binder.finite(aggregate.get('aggregate_active_interval_tps'), True), 'Aggregate output unavailable')
    require(len(requests) == 1 or binder.finite(aggregate.get('all_request_phase_overlap_s'), True), 'C2 overlap required')
    return {'eligible': not errors, 'errors': list(dict.fromkeys(errors)),
            'all_natural_stop': bool(requests) and all(r.get('finish_reason') == 'stop' for r in requests),
            'capped_lanes': [i for i, r in enumerate(requests) if r.get('finish_reason') == 'length'],
            'original_answer_grades': [r.get('quality') for r in requests],
            'scope': 'Generated-output interval speed only; caps are not completed-task speed. Answer correctness is annotation only.'}


def main():
    parser = argparse.ArgumentParser()
    for flag in ('original-prepared', 'headroom-prepared', 'source-lock', 'cache-helper', 'model-manifest', 'output'):
        parser.add_argument('--' + flag, required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Preserve prior views')
    readers = {name: load(name) for name in READERS}
    binder = readers['original'].readers(args.cache_helper)['binder']
    result = {'policy': 'User explicitly removes answer grades from speed ranking. Old graded reports remain immutable.',
              'measurement_scope': 'Output TPS, including valid capped output. No completed-task-speed or answer-equivalence claim.',
              'source_sha256': sha(__file__), 'comparisons': []}
    for pair in ('a026-a027', 'b005-b006'):
        for condition, reader in readers.items():
            path = ROOT / 'research' / ('context-pair-' + pair + '-v001') / condition / 'report.json'
            saved = read(path); prepared = args.original_prepared if condition == 'original' else args.headroom_prepared
            invocation = SimpleNamespace(pair=pair, a=saved['runs'][0], b=saved['runs'][1], prepared_a=prepared, prepared_b=prepared,
                original_prepared_a=args.original_prepared, original_prepared_b=args.original_prepared,
                source_lock=args.source_lock, cache_helper=args.cache_helper, model_manifest=args.model_manifest)
            fresh = binder.json_safe(reader.compare(invocation))
            if fresh != saved:
                raise ValueError('Fresh frozen source/control/stream recomputation differs from immutable graded report')
            rows = []
            for row in fresh['groups']:
                gates = {}
                for side in ('a', 'b'):
                    stage = row[side]; transport = []
                    for lane, evidence in enumerate(stage.get('requests', [])):
                        metrics = read(Path(stage['directory']) / row['id'] / ('request_' + str(lane)) / 'response.json')['metrics']
                        count = metrics.get('completion_tokens'); usage = metrics.get('usage') or {}
                        transport.append(metrics.get('saw_done') is True and not metrics.get('error')
                            and metrics.get('finish_reason') == evidence['finish_reason'] and type(count) is int
                            and count == usage.get('completion_tokens') == evidence['completion_tokens']
                            and 0 <= count <= evidence['max_output_tokens'] and evidence['prompt_tokens'] + count <= 131072)
                    gates[side] = output_gate(stage, transport, binder)
                comparison = row.get('comparison', {})
                paired_inputs = (not row.get('comparison_error') and row.get('global_comparison_issues') == []
                    and row.get('model_identity', {}).get('passed') is True and bool(row.get('identity'))
                    and all(i['actual_request_bytes'] for i in row['identity'])
                    and all(not p['comparison_issues'] and not p['payload_difference_keys'] for p in comparison.get('requests', [])))
                eligible = paired_inputs and all(gate['eligible'] for gate in gates.values())
                rows.append({'id': row['id'], 'original_graded_pair_eligible': row['qualified'], 'output_speed_eligible': eligible,
                    'output_speed_ratio_b_over_a': comparison.get('observed_aggregate_phase_ratio_b_over_a') if eligible else None,
                    'paired_inputs_pass': paired_inputs, 'gates': gates, 'identity': row.get('identity'),
                    'a': {k: row['a'].get(k) for k in ('requests', 'aggregate', 'overlap', 'memory')},
                    'b': {k: row['b'].get(k) for k in ('requests', 'aggregate', 'overlap', 'memory')}})
            result['comparisons'].append({'pair': pair, 'condition': condition, 'original_report_sha256': sha(path),
                'fresh_frozen_report_exact_match': True, 'eligible_pairs': sum(row['output_speed_eligible'] for row in rows), 'rows': rows})
    args.output.mkdir(parents=True)
    (args.output / 'report.json').write_bytes((json.dumps(result, indent=2, allow_nan=False) + '\n').encode())
    print(json.dumps([{k: item[k] for k in ('pair', 'condition', 'eligible_pairs')} for item in result['comparisons']]))


if __name__ == '__main__':
    main()
