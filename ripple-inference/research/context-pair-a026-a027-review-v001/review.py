"""Independent saved-output replay and paired-gate recomputation; no inference."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
WORKSPACE = next(p.parent for p in HERE.parents if p.name == 'outputs')
ROOT = WORKSPACE / 'outputs/worktrees/benchmark-validation/ripple-inference'
PACKAGE = ROOT / 'research/context-pair-a026-a027-v001'
EVALUATOR = ROOT / 'research/evaluator-isinstance-v001'
SUMMARY_SHA = 'eb3d845c8cabb4ccfd47d57a8236dcdf28bb1808223d546bcfde3f9765d348eb'
EVALUATOR_SHA = '7135c473a24b0a7ac119062b089a5440b8daf95564a7cde78e2fd3c3600c8bfd'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def load(path, name, expected):
    assert sha(path) == expected
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    prior = ROOT / 'research/context-pair-b005-b006-v001/summarize.py'
    assert sha(prior) == 'ff324f6a3a42cb428a3f38a6421f451d68f572128b944114d721de9564d8f8af'
    normalized = prior.read_bytes().replace(b'b005', b'a026').replace(b'b006', b'a027').replace(b'Pod B', b'Pod A').replace(b'Pod-B', b'Pod-A').replace(b'b_pair_', b'a_pair_')
    assert normalized == (PACKAGE / 'summarize.py').read_bytes()
    summarizer = load(PACKAGE / 'summarize.py', 'review_a_pair', SUMMARY_SHA)
    reader = load(EVALUATOR / 'revalidate.py', 'review_equal_replay', EVALUATOR_SHA)
    lock_path = ROOT / 'context-matrix-v001/source-lock.json'
    assert sha(lock_path) == reader.LOCK_SHA
    lock = read(lock_path)['files']
    reader.verify_fixtures(lock)
    old = reader.load(ROOT / 'context-matrix-v001/oracle.py', 'review_old_invoice',
                      lock['context-matrix-v001/oracle.py'])
    new = reader.load(EVALUATOR / 'oracle.py', 'review_new_invoice',
                      reader.NEW_ORACLE_SHA)
    binder = reader.load(ROOT / 'matrix-report-v001/report_matrix.py',
                         'review_frozen_binder',
                         '6c68263236da78bb6b74f83f7e5dec4e958ec9641e84c3cf18679ae3b3353ea3')
    source = EVALUATOR / 'results-003/revalidation.json'
    result = read(source)
    assert result['analysis_sha256'] == EVALUATOR_SHA
    assert len(result['slots']) == 76
    identities = {(s['run'], s['condition'], s['group'], s['lane'])
                  for s in result['slots']}
    assert len(identities) == 76
    groups = {(g['run'], g['condition'], g['group']): g for g in result['groups']}
    replayed, recovered, checked_hashes = [], [], 0
    with tempfile.TemporaryDirectory(prefix='replay-', dir=HERE) as scratch:
        for slot in result['slots']:
            if slot['status'] == 'missing_or_not_final_archive':
                continue
            group = groups[slot['run'], slot['condition'], slot['group']]
            stage = Path(group['original_stage_evidence']['directory'])
            lane = stage / slot['group'] / ('request_' + str(slot['lane']))
            for name, expected in slot['source_sha256'].items():
                assert sha(lane / name) == expected
                checked_hashes += 1
            saved = read(stage / 'summary.json')['groups'][0]['requests'][slot['lane']]
            assert saved['quality'] == slot['old_quality']
            if slot['status'] != 'evaluated_natural':
                continue
            response = read(lane / 'response.json')
            planned = read(stage / 'prepared-cases.json')[0]['requests'][slot['lane']]
            args = (planned['task']['id'], response['message'].get('content') or '',
                    response['metrics']['finish_reason'], Path(scratch))
            previous = reader.invoke(old, *args)
            revised = reader.invoke(new, *args)
            assert previous == slot['old_oracle'] and revised == slot['new_oracle']
            assert previous['pass'] is slot['old_quality_pass']
            assert slot['old_pass_reproduced'] is True
            record = {key: slot[key] for key in ('run', 'condition', 'group', 'lane')}
            record.update(old_pass=previous['pass'], new_pass=revised['pass'],
                          response_sha256=sha(lane / 'response.json'))
            replayed.append(record)
            if not previous['pass'] and revised['pass']:
                recovered.append(record)
    for key, group in groups.items():
        records = [s for s in result['slots']
                   if (s['run'], s['condition'], s['group']) == key]
        assert reader.supplement_gate(group['original_stage_evidence'], records,
                                      binder) == group['supplemental_semantic_qualification']
    assert len(replayed) == 62 and len(recovered) == 2
    assert all(s['run'] == 'b005' for s in recovered)
    summary_path = PACKAGE / 'summary-001/summary.json'
    summary = read(summary_path)
    assert summary['source_sha256'] == SUMMARY_SHA
    assert summary['input_sha256']['supplement'] == sha(source)
    paired = {}
    payload_pairs, changed_messages = 0, 0
    for condition, size in (('original', 16), ('headroom', 9)):
        report_path = PACKAGE / condition / 'report.json'
        report = read(report_path)
        assert summary['input_sha256'][condition] == sha(report_path)
        assert report['pair'] == 'a026-a027'
        assert report['source_sha256'] == summarizer.PINS[condition][1]
        assert all(bound['pass'] for bound in report['bindings'])
        assert len(report['groups']) == size
        rows = {row['id']: row for row in summary['conditions'][condition]['rows']}
        passed, newly_passed = [], []
        for row in report['groups']:
            assert len(row['a']['requests']) == len(row['b']['requests'])
            for lane in range(len(row['a']['requests'])):
                paths = [Path(row[side]['directory']) / row['id']
                         / ('request_' + str(lane)) for side in ('a', 'b')]
                assert (paths[0] / 'request.json').read_bytes() == (
                    paths[1] / 'request.json').read_bytes()
                payload_pairs += 1
                if read(paths[0] / 'response.json')['message'] != read(
                        paths[1] / 'response.json')['message']:
                    changed_messages += 1
            entries = {g['run']: g for g in result['groups']
                       if g['condition'] == condition and g['group'] == row['id']}
            records = {key: [s for s in result['slots'] if s['run'] == key
                            and s['condition'] == condition and s['group'] == row['id']]
                       for key in ('a026', 'a027')}
            gate = summarizer.supplemented_pair(row, entries, records, reader, binder)
            assert gate == rows[row['id']]['isinstance_supplement']
            assert rows[row['id']]['original_qualified'] is row['qualified']
            assert rows[row['id']]['original_ratio_b_over_a'] == row['qualified_aggregate_ratio_b_over_a']
            if gate['eligible']:
                passed.append(row['id'])
                if not row['qualified']:
                    newly_passed.append({'group': row['id'],
                                         'ratio_b_over_a': gate['ratio_b_over_a']})
        assert len(passed) == summary['conditions'][condition]['supplemental_qualified_pairs']
        paired[condition] = {'original_pairs': report['qualified_group_count'],
                             'supplemental_pairs': len(passed),
                             'newly_supplemental': newly_passed,
                             'all_group_gates_recomputed': size}
    assert paired['original']['original_pairs'] == 7
    assert paired['original']['supplemental_pairs'] == 7
    assert paired['headroom']['original_pairs'] == 7
    assert paired['headroom']['supplemental_pairs'] == 7
    original_reader = summarizer.load('original')
    cache_helper = WORKSPACE / 'outputs/benchmark/cache-control-v002/run_cold_stage.py'
    modules = original_reader.readers(cache_helper)
    utility = []
    original_report = read(PACKAGE / 'original/report.json')
    checkpoint = read(PACKAGE / 'utility-checkpoint-001/utility.json')
    for index, run in enumerate(original_report['runs']):
        directory = Path(run) / 'coding-short-c1-cap16384'
        current = modules['comparator'].load_run(directory)
        group = next(iter(current['planned']))
        lane = directory / group / 'request_0'
        response, request = read(lane / 'response.json'), read(lane / 'request.json')
        strict = modules['strict'].analyze_stream(lane / 'stream.jsonl',
            response['metrics']['completion_tokens'], 512, request['max_tokens'])
        saved = summary['utility']['lanes'][index]
        assert strict['final_usage_reconciled'] is True
        assert strict['counter_errors'] == []
        assert strict['reasoning_inner'] == saved['reasoning_inner']
        assert checkpoint['lanes'][index]['reasoning_inner'] == strict['reasoning_inner']
        for name in ('request.json', 'response.json', 'stream.jsonl'):
            assert sha(lane / name) == checkpoint['lanes'][index]['source_sha256'][name]
        rate = strict['reasoning_inner']
        assert rate['observed_tokens'] / rate['duration_s'] == rate['tokens_per_second']
        assert rate['fixed_window_actual_tokens'] / rate['fixed_window_s'] == rate['fixed_window_tps']
        utility.append({'run': Path(run).name, 'request_sha256': sha(lane / 'request.json'),
                        'reasoning_inner': rate, 'completion_tokens': response['metrics']['completion_tokens'],
                        'raw_stream_recomputed_matches_checkpoint_and_final_summary': True})
    assert utility[0]['request_sha256'] == utility[1]['request_sha256']
    report = {
        'verdict': 'Cleared separately labeled same-Pod-A supplemental paired report',
        'summarizer_sha256': SUMMARY_SHA, 'evaluator_sha256': EVALUATOR_SHA,
        'revalidation_sha256': sha(source), 'summary_sha256': sha(summary_path),
        'unique_slots': 76, 'natural_replayed_both_evaluators': len(replayed),
        'raw_file_hashes_verified': checked_hashes,
        'caps_retained': result['coverage_status_counts']['capped_inconclusive'],
        'pending_retained': result['coverage_status_counts'].get('missing_or_not_final_archive', 0),
        'supplemental_group_gates_recomputed': len(groups),
        'actual_request_pairs_byte_equal': payload_pairs,
        'generated_message_pairs_different': changed_messages,
        'all_full_oracle_outputs_match_author': True,
        'recovered_slots': recovered, 'conditions': paired, 'replayed_slots': replayed,
        'utility_independent_stream_audit': utility,
        'summarizer_byte_equal_after_run_and_pod_label_substitution': True,
        'scope': 'CPU replay only; no inference, source/evidence mutation or universal promotion. Windows child timeout tested; Linux resource limits not retested.'}
    (HERE / 'REVIEW.json').write_bytes((json.dumps(report, indent=2) + '\n').encode())
    print(json.dumps({key: report[key] for key in ('natural_replayed_both_evaluators',
        'raw_file_hashes_verified', 'supplemental_group_gates_recomputed', 'conditions')}))


if __name__ == '__main__':
    main()
