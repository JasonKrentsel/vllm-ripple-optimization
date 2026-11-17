"""Audit the frozen partial pod-B short comparison without remote actions."""
import argparse
import difflib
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
    assert sha(path) == expected
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--control', required=True)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--cache-helper', required=True)
    args = parser.parse_args()
    roots = [Path(args.control).resolve(), Path(args.candidate).resolve()]
    shared = load(ROOT / 'research/018-chunk512-analysis-v001/analyze_018.py', 'pod_b_shared018',
                  'aeed165fda6b569035470b53a8e39d314f67b22c4862c5c95a4ce92165d61dcd')
    prior = load(ROOT / 'research/019-chunk2048-analysis-v001/analyze_019.py', 'pod_b_shared019',
                 '9bf6ec2eccdd9e12debf4047c3184108ea00d38cafa20f2be1eb3cd71cd549d6')
    binder = shared.module(ROOT / 'matrix-report-v001/report_matrix.py', 'pod_b_binder',
                           '6c68263236da78bb6b74f83f7e5dec4e958ec9641e84c3cf18679ae3b3353ea3')
    helper = shared.module(Path(args.cache_helper).resolve(), 'pod_b_cache',
                           'dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579')
    strict = shared.module(ROOT / 'bench-v3-r2/stream_speed.py', 'pod_b_strict',
                           '50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd')
    overlap = shared.module(ROOT / 'research/agentic015016-analysis-v001/overlap_analysis.py',
                            'pod_b_overlap', '8cdaeec82bdfaa7c7cbabf615af0c00b8503cf338e10c95a842fc8e42bb8ba2f')
    capacity_module = shared.module(ROOT / 'bench-v3-r2/capacity_evidence.py', 'pod_b_capacity',
                                    'f021bf2f86065029369f521d57d1ec4fa16efeebc205ca46a8e79b19fb20a87f')
    report_path = HERE / 'matrix-report/report.json'
    matrix = read(report_path)
    pairs = [pair for pair in matrix['comparisons'] if pair['qualified'] and pair['repeat_bucket'] == '.']
    assert {pair['stage'] for pair in pairs} == {'general-short-c1', 'general-short-c2', 'reasoning-short-c1'}
    stages = []
    for pair in pairs:
        rows = [next(row for row in run['stages'] if row['stage'] == pair['stage'] and row['repeat_bucket'] == '.')
                for run in matrix['runs']]
        sides = []
        for root, row in zip(roots, rows):
            stage = Path(row['directory'])
            assert stage.parent == root and row['qualified']
            binding = binder.find_strict(stage)
            cache = binder.cache_evidence(stage, 'vllm', sha(root / 'inputs-manifest.json'), helper)
            assert cache['pass']
            value = prior.side(root, stage, row['requests'], binding, shared, overlap, strict)
            value['cache'] = cache
            sides.append(value)
        stages.append({'stage': pair['stage'], 'primary_phase': rows[0]['requests'][0]['primary_phase'],
                       'stage_controls_pass': True, 'aggregate': {'a': rows[0]['aggregate'], 'b': rows[1]['aggregate']},
                       'ratio_width15_over_width7': pair['qualified_aggregate_ratio_b_over_a'],
                       'identity': prior.identities(sides), 'sides': sides})
    feasibility = []
    for root in roots:
        folder = root / 'capacity'
        capacity = capacity_module.audit(read(folder / 'summary.json'),
                  [json.loads(line) for line in (folder / 'telemetry.jsonl').read_text().splitlines() if line])
        assert capacity == read(folder / 'capacity-evidence.json') and capacity['strict_sampled_overlap_gate_pass']
        assert capacity['server_prompt_tokens'] == [128992, 128991] and capacity['server_completion_tokens'] == [2048, 2048]
        smoke = read(root / 'smoke/summary.json')
        assert smoke['pass'] is True and len(smoke['checks']) == 4 and all(check['pass'] for check in smoke['checks'])
        state = read(root / 'state.json')
        assert 0 < state['sampled_peak_gpu_memory_bytes'] < 70000000000
        feasibility.append({'run': root.name, 'capacity': capacity, 'features_saved_pass_count': 4,
                            'state_phase': state['phase'], 'exit_code': state.get('exit_code'),
                            'guard_peak_at_archive_bytes': state['sampled_peak_gpu_memory_bytes'],
                            'source_sha256': {name: sha(root / name) for name in ('state.json', 'smoke/summary.json',
                               'capacity/summary.json', 'capacity/telemetry.jsonl', 'capacity/capacity-evidence.json')}})
    failed = read(roots[0] / 'pod-b-checks-001/summary.json')
    retry = read(roots[0] / 'pod-b-checks-002/summary.json')
    candidate_controller = read(roots[1] / 'pod-b-checks-001/summary.json')
    assert failed['pass'] is False and failed['feature_capacity_pass'] is True
    assert retry['pass'] is True and retry['matrix_only_retry'] is True
    for relative, expected in retry['reused_evidence_sha256'].items():
        assert sha(roots[0] / relative) == expected
    assert failed['gpu_uuid'] == retry['gpu_uuid'] == candidate_controller['gpu_uuid']
    failure_logs = {}
    for stage in ('general-short-c1', 'general-short-c2', 'reasoning-short-c1'):
        path = roots[0] / 'pod-b-checks-001' / (stage + '.log')
        text = path.read_text()
        assert "FileNotFoundError" in text and '/matrix-plan-003/README.md' in text
        failure_logs[stage] = {'sha256': sha(path), 'last_line': text.splitlines()[-1]}
    configs = [read(root / 'config.json') for root in roots]
    assert configs[0]['env'] == configs[1]['env']
    a, b = configs[0]['command'], configs[1]['command']
    changes = [{'operation': operation, 'width7': a[i:j], 'width15': b[k:l]}
               for operation, i, j, k, l in difflib.SequenceMatcher(a=a, b=b).get_opcodes() if operation != 'equal']
    result = {'analysis_sha256': sha(__file__), 'matrix_source_sha256': sha(report_path),
              'roots': list(map(str, roots)), 'same_gpu_uuid': retry['gpu_uuid'],
              'stages': stages, 'feasibility': feasibility, 'command_changes': changes,
              'environment_equal': True,
              'preserved_preflight_failure': {'initial_controller_sha256': sha(roots[0] / 'pod-b-checks-001/summary.json'),
                   'retry_controller_sha256': sha(roots[0] / 'pod-b-checks-002/summary.json'),
                   'reused_evidence_sha256': retry['reused_evidence_sha256'], 'failure_logs': failure_logs,
                   'scope': 'The three failed speed-stage preflights did not issue inference requests; smoke/capacity had already run and are preserved.'},
              'archive_partial': True, 'final_run_peak_known': False, 'long_quality_validated': False,
              'heldout_complete': False, 'coding_benchmark_complete': False, 'automatic_promotion': False,
              'limits': ['Within pod B only; no raw cross-pod comparison.',
                         'Candidate changes width7 to15 and adds CUDA graph capture size32.',
                         'Natural output paths differ; one trial per stage, no uncertainty estimate.',
                         'Acceptance/round counters describe full requests, not individual output phases.',
                         'Capacity forces output length; it is not natural long-context quality.',
                         'Saved quality validators with independent strict/cache/capacity rechecks; no inference/tool/oracle execution.']}
    (HERE / 'analysis.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'qualified_stages': len(stages), 'identity': {r['stage']: r['identity'] for r in stages},
                      'same_gpu_uuid': result['same_gpu_uuid'], 'archive_partial': True}))


if __name__ == '__main__':
    main()
