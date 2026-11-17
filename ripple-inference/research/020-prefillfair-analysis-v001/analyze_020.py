"""Recheck saved020 comparisons through existing pinned analysis helpers."""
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
    parser.add_argument('--ref016', required=True)
    parser.add_argument('--ref019', required=True)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--cache-helper', required=True)
    args = parser.parse_args()
    roots = {'016': Path(args.ref016).resolve(), '019': Path(args.ref019).resolve(),
             '020': Path(args.candidate).resolve()}
    shared = load(ROOT / 'research/018-chunk512-analysis-v001/analyze_018.py', 'shared018',
                  'aeed165fda6b569035470b53a8e39d314f67b22c4862c5c95a4ce92165d61dcd')
    prior = load(ROOT / 'research/019-chunk2048-analysis-v001/analyze_019.py', 'shared019',
                 '9bf6ec2eccdd9e12debf4047c3184108ea00d38cafa20f2be1eb3cd71cd549d6')
    binder = shared.module(ROOT / 'matrix-report-v001/report_matrix.py', 'fair_binder',
                           '6c68263236da78bb6b74f83f7e5dec4e958ec9641e84c3cf18679ae3b3353ea3')
    helper = shared.module(Path(args.cache_helper).resolve(), 'fair_cache',
                           'dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579')
    replay = shared.module(ROOT / 'resume-analysis-v001/replay_long_pair.py', 'fair_replay',
                           'b0f71d0ffe20f41033c0a43c40f98ed52b820089ad1e5e60f7f0b43f5f856177')
    strict = shared.module(ROOT / 'bench-v3-r2/stream_speed.py', 'fair_strict',
                           '50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd')
    overlap = shared.module(ROOT / 'research/agentic015016-analysis-v001/overlap_analysis.py',
                            'fair_overlap', '8cdaeec82bdfaa7c7cbabf615af0c00b8503cf338e10c95a842fc8e42bb8ba2f')
    cache = {tag: shared.replay_cache(root, binder, helper, replay) for tag, root in roots.items()}
    stages, comparisons, sources = {}, [], {}
    for reference in ('016', '019'):
        for condition in ('short', 'cold', 'warm'):
            report_path = HERE / ('compare-' + reference + '-' + condition) / 'comparison.json'
            report = read(report_path)
            sources[str(report_path.relative_to(HERE))] = sha(report_path)
            assert report['all_pairs_qualified'] and not report['global_comparison_issues']
            pair = report['pairs'][0]
            for index, tag in enumerate((reference, '020')):
                key = tag + '-' + condition
                if key in stages:
                    continue
                root = roots[tag]
                stage = root / ('matrix003-reasoning-short-c1' if condition == 'short' else
                                'replay128k-c2-001/' + condition + '/matrix003-reasoning-128k-c2')
                if condition == 'short':
                    binding = binder.find_strict(stage)
                    short_cache = binder.cache_evidence(stage, 'vllm', sha(root / 'inputs-manifest.json'), helper)
                    assert short_cache['pass']
                else:
                    binding = binder.bind_strict(root / 'replay128k-c2-001' / ('strict-' + condition + '.json'), stage)
                    short_cache = None
                selected = [request[('a', 'b')[index]] for request in pair['requests']]
                result = prior.side(root, stage, selected, binding, shared, overlap, strict)
                result['short_cache'] = short_cache
                result['aggregate'] = pair['phase_aggregate'][('a', 'b')[index]]
                first_outputs = [request['wall_started_unix'] + request['ttft_s'] for request in result['requests']]
                result['first_emitting_lane'] = first_outputs.index(min(first_outputs))
                result['first_output_gap_s'] = max(first_outputs) - min(first_outputs)
                stages[key] = result
            comparisons.append({'reference': reference, 'condition': condition,
                                'stage_controls_pass': True,
                                'aggregate_ratio_020_over_reference': pair['qualified_aggregate_phase_ratio_b_over_a'],
                                'identity': prior.identities([stages[reference + '-' + condition], stages['020-' + condition]])})
    capacity_module = shared.module(ROOT / 'bench-v3-r2/capacity_evidence.py', 'fair_capacity',
                                    'f021bf2f86065029369f521d57d1ec4fa16efeebc205ca46a8e79b19fb20a87f')
    folder = roots['020'] / 'capacity'
    capacity = capacity_module.audit(read(folder / 'summary.json'),
                [json.loads(line) for line in (folder / 'telemetry.jsonl').read_text().splitlines() if line])
    assert capacity == read(folder / 'capacity-evidence.json') and capacity['strict_sampled_overlap_gate_pass']
    assert capacity['server_prompt_tokens'] == [128992, 128991] and capacity['server_completion_tokens'] == [2048, 2048]
    smoke = read(roots['020'] / 'smoke/summary.json')
    assert smoke['pass'] is True and len(smoke['checks']) == 4 and all(check['pass'] for check in smoke['checks'])
    configs = {tag: read(root / 'config.json') for tag, root in roots.items()}
    command_changes = {}
    for tag in ('016', '019'):
        assert configs[tag]['env'] == configs['020']['env']
        a, b = configs[tag]['command'], configs['020']['command']
        command_changes[tag] = [{'operation': operation, 'reference': a[i:j], '020': b[k:l]}
                                for operation, i, j, k, l in difflib.SequenceMatcher(a=a, b=b).get_opcodes()
                                if operation != 'equal']
    result = {'analysis_sha256': sha(__file__), 'roots': {k: str(v) for k, v in roots.items()},
              'source_reports': sources, 'stages': stages, 'comparisons': comparisons,
              'cache_evidence': cache, 'command_changes': command_changes, 'environments_equal': True,
              'capacity_reaudit': capacity,
              'capacity_source_sha256': {name: sha(folder / name) for name in ('summary.json', 'telemetry.jsonl', 'capacity-evidence.json')},
              'features_saved_pass_count': 4,
              'guard_state': {'source_sha256': sha(roots['020'] / 'state.json'),
                              'sampled_peak_bytes': read(roots['020'] / 'state.json')['sampled_peak_gpu_memory_bytes']},
              'heldout_complete': False, 'full_agentic_suite_complete': False, 'automatic_promotion': False,
              'limits': ['Only measured output intervals are ranked; TTFT is supporting context.',
                         'Long natural outputs differ. First-output alignment and interior windows support a scheduling interpretation, not a kernel-level causal proof.',
                         'One trial per condition; no uncertainty estimate or steady-state claim.',
                         'Whole-request draft counts cannot be attributed to reasoning.',
                         'Saved quality validators plus independent accounting/cache/capacity rechecks; no model or generated-code execution.']}
    (HERE / 'analysis.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'comparisons': len(comparisons), 'unique_run_stages': len(stages),
                      'identity': comparisons, 'capacity_reaudit_pass': True, 'command_changes': command_changes}))


if __name__ == '__main__':
    main()
