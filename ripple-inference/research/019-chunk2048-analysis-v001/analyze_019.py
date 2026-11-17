"""Compact pinned offline reports and recheck saved019 capacity/replay evidence."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path, name, expected):
    assert sha(path) == expected, 'Frozen source differs: ' + str(path)
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def side(root, stage, requests, binding, shared, overlap, strict):
    assert binding['pass']
    group = read(stage / 'summary.json')['groups'][0]
    lanes, hashes, intervals = [], [], []
    for lane, selected in enumerate(requests):
        directory = stage / group['id'] / ('request_' + str(lane))
        response = read(directory / 'response.json')
        metrics = response['metrics']
        intervals.append((metrics['wall_started_unix'], metrics['wall_finished_unix']))
        lanes.append({key: selected[key] for key in ('quality', 'completion_tokens',
                      'prompt_tokens', 'finish_reason', 'primary_phase',
                      'primary_full', 'primary_first512', 'speculation')})
        lanes[-1].update(lane=lane, ttft_s=metrics['first_output_delta_s'],
                         response_s=metrics['response_s'],
                         wall_started_unix=metrics['wall_started_unix'],
                         secondary_reasoning=selected.get('secondary_reasoning'))
        hashes.append({'request': sha(directory / 'request.json'),
                       'response': sha(directory / 'response.json'),
                       'stream': sha(directory / 'stream.jsonl'),
                       'reasoning_utf8': shared.text_hash(response['message'].get('reasoning_content')),
                       'final_utf8': shared.text_hash(response['message'].get('content'))})
    return {'run': root.name, 'strict_binding': binding, 'requests': lanes,
            'hashes': hashes,
            'overlap': overlap.measure_pair(stage, strict) if len(lanes) == 2 else None,
            'operating_state_in_request_walls': shared.operating_samples(root, intervals)}


def identities(sides):
    result = [{'actual_request_bytes_equal': a['request'] == b['request'],
               'reasoning_bytes_equal': a['reasoning_utf8'] == b['reasoning_utf8'],
               'final_bytes_equal': a['final_utf8'] == b['final_utf8']}
              for a, b in zip(sides[0]['hashes'], sides[1]['hashes'])]
    assert all(item['actual_request_bytes_equal'] for item in result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--a', required=True)
    parser.add_argument('--b', required=True)
    parser.add_argument('--cache-helper', required=True)
    args = parser.parse_args()
    roots = [Path(args.a).resolve(), Path(args.b).resolve()]
    shared = load(ROOT / 'research/018-chunk512-analysis-v001/analyze_018.py',
                  'prior_chunk_analysis', 'aeed165fda6b569035470b53a8e39d314f67b22c4862c5c95a4ce92165d61dcd')
    binder = shared.module(ROOT / 'matrix-report-v001/report_matrix.py', 'chunk019_binder',
                           '6c68263236da78bb6b74f83f7e5dec4e958ec9641e84c3cf18679ae3b3353ea3')
    helper = shared.module(Path(args.cache_helper).resolve(), 'chunk019_cache',
                           'dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579')
    replay = shared.module(ROOT / 'resume-analysis-v001/replay_long_pair.py', 'chunk019_replay',
                           'b0f71d0ffe20f41033c0a43c40f98ed52b820089ad1e5e60f7f0b43f5f856177')
    strict = shared.module(ROOT / 'bench-v3-r2/stream_speed.py', 'chunk019_strict',
                           '50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd')
    overlap = shared.module(ROOT / 'research/agentic015016-analysis-v001/overlap_analysis.py',
                            'chunk019_overlap', '8cdaeec82bdfaa7c7cbabf615af0c00b8503cf338e10c95a842fc8e42bb8ba2f')
    cache = [shared.replay_cache(root, binder, helper, replay) for root in roots]
    matrix_path = HERE / 'matrix-report/report.json'
    matrix = read(matrix_path)
    assert matrix['analysis_sha256'] == sha(ROOT / 'matrix-report-v001/report_matrix.py')
    stages = []
    expected = {'coding-short-c1', 'coding-short-c2', 'general-short-c1',
                'general-short-c2', 'reasoning-short-c1'}
    matched = [pair for pair in matrix['comparisons']
               if pair['repeat_bucket'] == '.' and pair['qualified']]
    assert {pair['stage'] for pair in matched} == expected
    for pair in matched:
        rows = [next(row for row in run['stages'] if row['stage'] == pair['stage']
                     and row['repeat_bucket'] == '.' and row['output_cap'] == pair['output_cap'])
                for run in matrix['runs']]
        sides = []
        for root, row in zip(roots, rows):
            stage = Path(row['directory'])
            assert stage.parent == root and row['qualified']
            binding = binder.find_strict(stage)
            current_cache = binder.cache_evidence(stage, 'vllm', sha(root / 'inputs-manifest.json'), helper)
            assert current_cache['pass']
            result = side(root, stage, row['requests'], binding, shared, overlap, strict)
            result['cache'] = current_cache
            sides.append(result)
        stages.append({'stage': pair['stage'], 'primary_phase': rows[0]['requests'][0]['primary_phase'],
                       'stage_controls_pass': True, 'aggregate': {'a': rows[0]['aggregate'], 'b': rows[1]['aggregate']},
                       'aggregate_ratio': pair['qualified_aggregate_ratio_b_over_a'],
                       'identity': identities(sides), 'sides': sides})
    for condition in ('cold', 'warm'):
        report = read(HERE / ('compare-' + condition) / 'comparison.json')
        assert report['all_pairs_qualified'] and not report['global_comparison_issues']
        pair = report['pairs'][0]
        sides = []
        for index, root in enumerate(roots):
            folder = root / 'replay128k-c2-001'
            stage = folder / condition / 'matrix003-reasoning-128k-c2'
            binding = binder.bind_strict(folder / ('strict-' + condition + '.json'), stage)
            selected = [r[('a', 'b')[index]] for r in pair['requests']]
            sides.append(side(root, stage, selected, binding, shared, overlap, strict))
        stages.append({'stage': condition + '-128k-c2', 'primary_phase': 'reasoning_inner',
                       'stage_controls_pass': True, 'aggregate': pair['phase_aggregate'],
                       'aggregate_ratio': pair['qualified_aggregate_phase_ratio_b_over_a'],
                       'identity': identities(sides), 'sides': sides})
    capacity_module = shared.module(ROOT / 'bench-v3-r2/capacity_evidence.py',
                                    'chunk019_capacity', 'f021bf2f86065029369f521d57d1ec4fa16efeebc205ca46a8e79b19fb20a87f')
    folder = roots[1] / 'capacity'
    capacity_summary = read(folder / 'summary.json')
    samples = [json.loads(line) for line in (folder / 'telemetry.jsonl').read_text().splitlines() if line]
    capacity = capacity_module.audit(capacity_summary, samples)
    assert capacity == read(folder / 'capacity-evidence.json') and capacity['strict_sampled_overlap_gate_pass']
    assert capacity['server_prompt_tokens'] == [128992, 128991]
    assert capacity['server_completion_tokens'] == [2048, 2048]
    smoke = read(roots[1] / 'smoke/summary.json')
    assert smoke['pass'] is True and len(smoke['checks']) == 4
    assert all(check['pass'] is True for check in smoke['checks'])
    original = read(roots[1] / 'inputs-manifest.json')
    operations = read(roots[1] / 'inputs-manifest.operations001.json')
    before = {item['path']: item['sha256'] for item in original['files']}
    after = {item['path']: item['sha256'] for item in operations['files']}
    differences = [{'path': name, 'before_sha256': before.get(name), 'after_sha256': after.get(name)}
                   for name in sorted(before.keys() | after.keys()) if before.get(name) != after.get(name)]
    assert {row['path'] for row in differences} == {'hash_run_inputs.py', 'stop_run.py',
               'reset_owned_prefix.py', 'profile-tools/long-context-c1-prepared.json'}
    configs = [read(root / 'config.json') for root in roots]
    assert len(configs[0]['command']) == len(configs[1]['command']) and configs[0]['env'] == configs[1]['env']
    command_diff = [{'index': i, 'argument': configs[0]['command'][i-1] if i else None, '016': a, '019': b}
                    for i, (a, b) in enumerate(zip(configs[0]['command'], configs[1]['command'])) if a != b]
    result = {'analysis_sha256': sha(__file__), 'runs': [str(p) for p in roots],
              'source_reports': {str(path.relative_to(HERE)): sha(path) for path in [matrix_path,
                    HERE / 'compare-cold/comparison.json', HERE / 'compare-warm/comparison.json']},
              'command_differences': command_diff, 'environment_equal': True, 'stages': stages,
              'cache_evidence': cache, 'capacity_reaudit': capacity,
              'capacity_source_sha256': {name: sha(folder / name) for name in ('summary.json', 'telemetry.jsonl', 'capacity-evidence.json')},
              'features_saved_pass_count': 4, 'smoke_summary_sha256': sha(roots[1] / 'smoke/summary.json'),
              'operations_snapshot': {'original_manifest_sha256': sha(roots[1] / 'inputs-manifest.json'),
                                     'supplement_manifest_sha256': sha(roots[1] / 'inputs-manifest.operations001.json'),
                                     'changed_or_added_paths': differences,
                                     'note': 'Original snapshot retained. Operations/provenance helpers and a separate profile fixture differ; serving command/model/benchmark sources do not.'},
              'guard_states': [{'source_sha256': sha(root / 'state.json'),
                                'sampled_peak_bytes': read(root / 'state.json')['sampled_peak_gpu_memory_bytes']} for root in roots],
              'heldout_validation_complete': False, 'automatic_promotion': False,
              'limits': ['Single trial per stage; no uncertainty estimate.',
                         'Long natural trajectories and finite-pair overlap differ.',
                         'Saved harness correctness plus independently rebound accounting/cache/capacity evidence; no generated code or oracle reexecution.',
                         'Whole-request acceptance is not reasoning-phase acceptance.',
                         'No cross-pod ranking or proof of performance on the future72GB GPU.']}
    (HERE / 'analysis.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'stages': len(stages), 'request_pairs': sum(len(row['identity']) for row in stages),
                      'identity': {row['stage']: row['identity'] for row in stages},
                      'command_differences': command_diff, 'capacity_reaudit_pass': True}))


if __name__ == '__main__':
    main()
