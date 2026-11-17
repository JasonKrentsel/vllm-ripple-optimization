"""Offline separate16384 headroom condition; original4096 evidence remains unchanged."""
import argparse
import ast
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
LOCK_SHA = '3fa9c3ceb7f3672dbc627b42f5becb9e88d4a85a3ad9c06e074b1509847b7b51'
CONTROLLERS = {
    '7aa4a2c3cd3aa079de5c01fcdf0f50f3ca10e1cef38138673d6fb158e76985e4': 'GPU-1aaf8f38-ab38-e99b-e8a6-b0d39085b2be',
    'a199bdeabe42916f09ca16ff3eca2f7935be9b88240772e0c40c357a22d9f4c5': 'GPU-24e0b34a-47c3-c754-8cbb-d7e7f8730d6d',
}
SELECTION_SHA = 'c977f97ac79c3dab79ce7570be274dce1c3f46d94f9fca0675644c01e946e988'
AUDIT_SHA = 'd827943b98ad5a8eb72f3ec9a2fde950f57ddd133e1feff6341855aa064db15f'
BUILDER_SHA = '07e69d07b094e00cac019f77ceddbe9e5c45370e15377fefc603c690aba49741'
ORIGINAL_READER_SHA = '8d17b294cd3f5292e4deea454e8d5f26b50a1e6155c5aa008bbc83cbcccba624'

PAIRS = {
    'a026-a027': ('candidate-vllm-width15-persistent-026', 'candidate-vllm-width15-prefillfair-027'),
    'b005-b006': ('pod-b-context-width7-control-005', 'pod-b-context-width15-candidate-006'),
}
GROUPS = ['meaningful-coding-4k-c1', 'meaningful-coding-4k-c2', 'meaningful-general-64k-c2',
          'meaningful-coding-64k-c2', 'meaningful-general-114k-c2', 'meaningful-coding-32k-c1',
          'meaningful-general-64k-c1', 'meaningful-coding-64k-c1', 'meaningful-general-114k-c1']

PINS = {
    'comparator': ('speed-compare-v002/compare_speed.py', 'bfbdd583c0289e9e0f4c8822e975a74d61e137a1c8482e574a3dbe02073fd103'),
    'windows': ('speed-compare-v002/reasoning_windows.py', '65a481d929727de517febe3c74660f0314729490fc469b1f8b593247f721d037'),
    'binder': ('matrix-report-v001/report_matrix.py', '6c68263236da78bb6b74f83f7e5dec4e958ec9641e84c3cf18679ae3b3353ea3'),
    'strict': ('bench-v3-r2/stream_speed.py', '50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd'),
    'strict_v1': ('bench-v3-r2/stream_speed_v1.py', 'be671e9d2c2104ef93bfea5153e767887414ccde40f2dc2451920f2c14de3ce4'),
    'overlap': ('research/agentic015016-analysis-v001/overlap_analysis.py', '8cdaeec82bdfaa7c7cbabf615af0c00b8503cf338e10c95a842fc8e42bb8ba2f'),
    'telemetry': ('bench-v2/telemetry.py', '03c55be5208ca70f1b1429ad1a03166a921a420ad4bd45e66b8ff8c636f8cce3'),
}
CACHE_SHA = 'dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579'
RESET_SHA = '87de55c0936c3247e14cb4f4f5f9e57963d6fe8d90b1c20e0d43a2e5e30cb505'
RESET_PROOFS = {
    RESET_SHA: 'Exact Python/script/config argument shape, resolved paths and live/recorded config equality.',
    '1b09084d0449281ab32a5d4bbf1064166f37673c7c108480ff24ed3064957ad8': 'Legacy absolute guard/config argv-membership check and owned ready state; no independent exact-argv/config-content check.',
}
SNAPSHOT_SHA = '218d60b3864d80767f74bf87d2cc5241beb09e1137e72943a02d1c121438aafb'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path, name, expected):
    require(sha(path) == expected, 'Frozen reader changed: ' + str(path))
    sys.path.insert(0, str(Path(path).parent))
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def readers(cache_path):
    result = {name: load(ROOT / path, 'context_' + name, digest) for name, (path, digest) in PINS.items()}
    result['cache'] = load(cache_path, 'context_cache', CACHE_SHA)
    return result


def manifest_files(value):
    entries = value.get('files')
    if isinstance(entries, dict):
        result = {name: row['sha256'] for name, row in entries.items()}
    elif isinstance(entries, list):
        result = {row['path']: row['sha256'] for row in entries}
        require(len(result) == len(entries), 'Duplicate manifest file path')
    else:
        raise ValueError('Manifest files must be a mapping or list')
    return result


def verify_outer_cap_only(original, candidate):
    """Compare complete objects; only the outer request output limits may differ."""
    require(isinstance(original, list) and len(original) == 1 and isinstance(candidate, list) and len(candidate) == 1,
            'Expected one prepared group per selected file')
    restored = copy.deepcopy(candidate)
    require(len(original[0]['requests']) == len(candidate[0]['requests']), 'Lane count changed')
    for before, after in zip(original[0]['requests'], restored[0]['requests']):
        require(type(before['max_tokens']) is int and before['max_tokens'] == 4096
                and type(after['max_tokens']) is int and after['max_tokens'] == 16384, 'Wrong original/headroom outer cap')
        require(type(after['local_prompt_tokens']) is int and after['local_prompt_tokens'] + 16384 <= 131072,
                'Headroom prompt plus output reserve exceeds window')
        after['max_tokens'] = 4096
    require(original == restored, 'Prepared data changed beyond the outer output cap')


def bind_run(run, prepared, lock_path, original_prepared):
    original_reader = load(ROOT / 'research/context-comparison-v001/compare_context.py', 'headroom_original_binding', ORIGINAL_READER_SHA)
    original = original_reader.bind_run(run, original_prepared, lock_path)
    require(original['controller']['completed'] is True, 'Original full matrix must finish before headroom')
    report = read(run / 'context-headroom-controller-001/summary.json')
    code = run / 'context-headroom-controller-001/controller.py'
    code_sha = sha(code)
    require(code_sha in CONTROLLERS, 'Unknown headroom owner controller revision')
    gpu = CONTROLLERS[code_sha]
    require(gpu == original['gpu_uuid'] and report['run_id'] == run.name, 'Headroom run/GPU differs from original condition')
    assigned = [node.value.value for node in ast.parse(code.read_text()).body if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == 'GPU' for target in node.targets)
                and isinstance(node.value, ast.Constant)]
    require(assigned == [gpu], 'Headroom controller GPU constant differs')
    require(report['source_lock_sha256'] == LOCK_SHA and report['prepared_audit_sha256'] == AUDIT_SHA,
            'Headroom source/audit binding differs from frozen condition')
    require(report['groups_planned'] == GROUPS, 'Headroom controller selection differs')
    for name, digest in original['controller']['bindings_sha256'].items():
        require(report['bindings_sha256'].get(name) == digest, 'Headroom did not retain original source/config binding')
    for name, expected in report['bindings_sha256'].items():
        path = (run / name).resolve()
        require(path.parent == run.resolve() and sha(path) == expected, 'Headroom bound input changed: ' + name)
    extras = set(report['bindings_sha256']) - set(original['controller']['bindings_sha256'])
    require(len(extras) == 1, 'Headroom supplemental manifest missing or ambiguous')
    supplement_path = run / next(iter(extras)); supplement = read(supplement_path)
    files = manifest_files(supplement)
    require(code_sha in [digest for name, digest in files.items() if name.endswith(('run_context_headroom.py', 'pod-b-run-context-headroom.py'))],
            'Headroom controller not bound by supplemental manifest')
    audit_path = prepared / 'prepared-audit.json'
    require(sha(audit_path) == AUDIT_SHA and sha(prepared / 'selection.json') == SELECTION_SHA,
            'Headroom prepared audit/selection bytes differ')
    audit = read(audit_path); parent = read(original_prepared / 'prepared-audit.json')
    require(audit['cap'] == 16384 and audit['groups'] == 9 and audit['requests'] == 13 and audit['selected_groups'] == GROUPS
            and read(prepared / 'selection.json') == GROUPS and audit['selection_sha256'] == SELECTION_SHA, 'Headroom selection/cap/count differs')
    require(audit['parent_audit']['sha256'] == original['prepared_audit_sha256'] and audit['parent_audit']['cap'] == 4096,
            'Headroom parent audit differs')
    require(audit['source_lock_sha256'] == LOCK_SHA and audit['builder_sha256'] == BUILDER_SHA,
            'Headroom builder/source identity differs')
    require(audit['source_sha256'] == parent['source_sha256'] and audit['tokenizer_sha256'] == parent['tokenizer_sha256']
            and audit['original_prepared_sha256'] == parent['prepared_sha256'], 'Headroom original source/tokenizer/input identities differ')
    require(set(audit['prepared_sha256']) == {group + '.json' for group in GROUPS} | {'all-prepared.json'}, 'Headroom prepared closure differs')
    selected, expected_diffs, counts = [], [], []
    for group in GROUPS:
        name = group + '.json'; before_path = original_prepared / name; after_path = prepared / name
        before, after = read(before_path), read(after_path)
        verify_outer_cap_only(before, after)
        require(sha(before_path) == parent['prepared_sha256'][name] and sha(after_path) == audit['prepared_sha256'][name], 'Prepared bytes differ from bound audits')
        selected.append(after[0])
        counts.append({'id': group, 'prompt_tokens': [r['local_prompt_tokens'] for r in after[0]['requests']]})
        expected_diffs.append({'file': name, 'source_sha256': sha(before_path), 'output_sha256': sha(after_path),
            'changes': [{'path': '/0/requests/' + str(lane) + '/max_tokens', 'before': 4096, 'after': 16384} for lane in range(after[0]['concurrency'])]})
    require(read(prepared / 'all-prepared.json') == selected and audit['counts'] == counts
            and audit['exact_structural_diff'] == expected_diffs, 'Headroom aggregate/count/diff evidence differs')
    closure = {**audit['prepared_sha256'], 'prepared-audit.json': AUDIT_SHA, 'selection.json': SELECTION_SHA}
    for name, expected in closure.items():
        require(sha(prepared / name) == expected and files.get('prepared/context-headroom-v001/' + name) == expected,
                'Headroom input absent/changed in supplemental snapshot: ' + name)
    result = dict(original)
    result.update(controller=report, controller_sha256=code_sha, prepared_audit_sha256=AUDIT_SHA,
                  original_controller_sha256=original['controller_sha256'], original_prepared_audit_sha256=original['prepared_audit_sha256'],
                  original_condition_status='Original4096 flags remain in their own archive/report; no replacement.',
                  headroom_supplement_sha256=sha(supplement_path), selection_sha256=SELECTION_SHA,
                  outer_cap_only_comparison_pass=True, headroom_builder_sha256=BUILDER_SHA)
    return result

def controls(run, group, bound, cache):
    report = bound['controller']
    names = (group + '-reset', group, group + '-snapshot', group + '-strict')
    rows = []
    for name in names:
        found = [row for row in report['steps'] if row.get('name') == name]
        require(len(found) == 1, 'Stage control missing/ambiguous: ' + name)
        rows.append(found[0])
    require(rows[0]['returncode'] == 0 and rows[2]['returncode'] == 0, 'Reset or post-stage snapshot failed')
    require(all(left['finished_unix'] <= right['started_unix'] for left, right in zip(rows, rows[1:])), 'Controller step chronology overlaps/reverses')
    identities = set()
    for row in rows:
        require(row['finished_unix'] >= row['started_unix'], 'Invalid controller interval')
        for label in ('state_before', 'state_after'):
            state = row[label]
            require(state['phase'] == 'ready' and state['run_id'] == run.name
                    and type(state['sampled_peak_gpu_memory_bytes']) is int and 0 < state['sampled_peak_gpu_memory_bytes'] < 70_000_000_000, 'Stage ready/memory state failed')
            identities.add((state['supervisor_pid'], state['server_pid']))
    require(len(identities) == 1, 'Owned PID continuity changed within stage')
    reset_dir = run / ('prefix-reset-headroom-' + group)
    reset = read(reset_dir / 'summary.json')
    require(reset.get('pass') is True and reset.get('reset_confirmed') is True and reset['run_id'] == run.name
            and reset['label'] == 'headroom-' + group and reset['helper_sha256'] == CACHE_SHA
            and reset.get('driver_sha256') == bound['reset_driver_sha256'], 'Saved idle reset confirmation differs')
    require(cache.reset_succeeded('vllm', read(reset_dir / 'reset-response.json')), 'Raw reset response did not confirm success')
    snapshots = []
    hashes = {str((reset_dir / name).relative_to(run)): sha(reset_dir / name) for name in ('summary.json', 'reset-response.json')}
    for name in ('before-idle', 'before-reset', 'after-reset'):
        path = reset_dir / (name + '.prom'); value = cache.parse_metrics(path.read_text(), 'vllm')
        cache.require_idle(value, 'vllm'); snapshots.append(value)
        hashes[path.relative_to(run).as_posix()] = sha(path)
    for first, second in zip(snapshots, snapshots[1:]):
        deltas = cache.compare_counters(first, second, 'vllm')
        require(bool(deltas) and all(row['coverage'] == 'both' and row['delta'] == 0 for row in deltas), 'Reset counter continuity differs')
    after_dir = run / ('evidence-after-headroom-' + group)
    after_report = read(after_dir / 'snapshot.json')
    require(after_report['run_id'] == run.name, 'Post-stage snapshot belongs to another run')
    for name, item in after_report['files'].items():
        path = (after_dir / name).resolve()
        require(path.parent == after_dir.resolve() and sha(path) == item['sha256'], 'Snapshot raw-file hash mismatch')
        hashes[path.relative_to(run.resolve()).as_posix()] = sha(path)
    after = cache.parse_metrics((after_dir / 'metrics.txt').read_text(), 'vllm'); cache.require_idle(after, 'vllm')
    delta = cache.compare_counters(snapshots[-1], after, 'vllm')
    require(bool(delta) and all(row['coverage'] == 'both' and row['delta'] >= 0 for row in delta), 'Stage counters disappeared/decreased')
    final_state = after_report['state']
    require((final_state['supervisor_pid'], final_state['server_pid']) in identities, 'Snapshot PID continuity differs')
    require(all(pid in {p['pid'] for p in after_report['processes']} for pid in next(iter(identities))), 'Owned processes absent from snapshot')
    return {'pass': True, 'benchmark_returncode': rows[1]['returncode'], 'strict_returncode': rows[3]['returncode'],
            'benchmark_interval_unix': [rows[1]['started_unix'], rows[1]['finished_unix']],
            'counter_deltas': delta, 'source_sha256': hashes, 'pid_pair': list(next(iter(identities))),
            'counter_scope': 'Cold nonforcing reset plus cumulative idle metrics before/after stage. Positive pair hits remain reported.',
            'process_scope': 'Recorded PID continuity and one post-stage process-start snapshot; not two independent process-start-time samples.'}


def stage(run, prepared, group, bound, modules):
    directory = run / ('context-headroom-' + group)
    if not (directory / 'summary.json').is_file():
        return {'group': group, 'status': 'missing_or_incomplete', 'qualified': False, 'directory': str(directory)}
    result = {'group': group, 'directory': str(directory), 'qualified': False, 'errors': []}
    try:
        current = modules['comparator'].load_run(directory)
        require(not current['issues'], '; '.join(current['issues']))
        require(current['server_manifest']['sha256'] == bound['server_sha256'], 'Stage server manifest differs')
        require(current['tokenizer_hashes'] == bound['tokenizer_sha256'], 'Stage tokenizer differs from prepared audit')
        require(read(directory / 'prepared-cases.json') == read(prepared / (group + '.json')), 'Stage prepared payload differs')
        require(set(current['completed']) == {group} and set(current['planned']) == {group}, 'Wrong or incomplete stage groups')
        cache = controls(run, group, bound, modules['cache'])
        result['cache'] = cache
        binding = modules['binder'].find_strict(directory)
        result['strict'] = binding
        samples = [json.loads(line) for line in (directory / 'telemetry.jsonl').read_text().splitlines() if line]
        monitor = modules['telemetry'].Telemetry.__new__(modules['telemetry'].Telemetry)
        monitor.engine, monitor.samples = 'vllm', samples
        monitoring = monitor.summary()
        require(monitoring == current['summary']['telemetry'], 'Raw telemetry summary differs')
        memory = modules['comparator'].run_memory(current)
        memory['pass'] = bool(memory['pass'] and memory['sampled_peak_bytes'] < 70_000_000_000)
        result.update(memory=memory, telemetry=monitoring)
        lanes = []
        for lane in range(current['planned'][group]['concurrency']):
            evidence = modules['comparator'].request_evidence(current, group, lane, 1024)
            root = directory / group / ('request_' + str(lane))
            response = read(root / 'response.json'); request = read(root / 'request.json')
            strict = modules['strict'].analyze_stream(root / 'stream.jsonl', response['metrics'].get('completion_tokens'), 512, request['max_tokens'])
            evidence['secondary_reasoning'] = strict['reasoning_inner']
            evidence['strict_counter_errors'] = strict['counter_errors']
            evidence['strict_final_reconciled'] = strict['final_usage_reconciled']
            target = {'4k': 4096, '32k': 32768, '64k': 65536, '114k': 114688}[current['planned'][group]['context']]
            prompt = evidence.get('prompt_tokens')
            prepared_count = current['planned'][group]['requests'][lane]['local_prompt_tokens']
            evidence['context_count_pass'] = bool(type(prompt) is int and target - 128 <= prompt <= target
                and type(prepared_count) is int and prompt == prepared_count == evidence.get('local_prompt_tokens')
                and evidence.get('server_prompt_matches_local') is True and request['max_tokens'] == 16384)
            evidence['hashes'] = {'actual_request_bytes': sha(root / 'request.json'), 'stream': sha(root / 'stream.jsonl'),
                                 **{name + '_utf8': hashlib.sha256((response['message'].get(name) or '').encode()).hexdigest() for name in ('reasoning_content', 'content')}}
            evidence['ttft_s'] = response['metrics'].get('first_output_delta_s')
            start, end = cache['benchmark_interval_unix']
            req_start, req_end = response['metrics'].get('wall_started_unix'), response['metrics'].get('wall_finished_unix')
            evidence['controller_time_scope_pass'] = bool(modules['binder'].finite(req_start, True)
                and modules['binder'].finite(req_end, True) and start <= req_start <= req_end <= end)
            evidence.pop('payload', None)
            lanes.append(evidence)
        result.update(requests=lanes, aggregate=modules['comparator'].aggregate(lanes),
                      overlap=modules['overlap'].measure_pair(directory, modules['strict']) if len(lanes) == 2 and all(r['strict_final_reconciled'] and not r['strict_counter_errors'] for r in lanes) else None)
        overlap_ok = len(lanes) == 1 or (result['aggregate'].get('all_request_phase_overlap_s') or 0) > 0
        result['qualified'] = bool(binding['pass'] and memory['pass'] and monitoring.get('no_observed_preemptions_or_retractions') is True
                                   and result['aggregate'].get('available') is True and modules['binder'].finite(result['aggregate'].get('aggregate_active_interval_tps'), True)
                                   and cache['benchmark_returncode'] == cache['strict_returncode'] == 0 and overlap_ok
                                   and all(r['eligible_before_memory_and_concurrency'] and r['strict_final_reconciled'] and not r['strict_counter_errors']
                                           and r['context_count_pass'] and r['controller_time_scope_pass'] and modules['binder'].valid_phase(r) for r in lanes))
        result['status'] = 'qualified' if result['qualified'] else 'complete_not_qualified'
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RuntimeError, OverflowError) as error:
        result['status'] = 'invalid_or_incomplete_evidence'
        result['errors'].append(type(error).__name__ + ': ' + str(error))
    return result


def compare(args):
    roots = [Path(args.a).resolve(), Path(args.b).resolve()]
    require(tuple(root.name for root in roots) == PAIRS[args.pair], 'Only the named same-pod pair is allowed; cross-pod ranking is refused')
    modules = readers(Path(args.cache_helper).resolve())
    prepared = [Path(args.prepared_a).resolve(), Path(args.prepared_b).resolve()]
    original_prepared = [Path(args.original_prepared_a).resolve(), Path(args.original_prepared_b).resolve()]
    bindings = [bind_run(root, inputs, Path(args.source_lock), original) for root, inputs, original in zip(roots, prepared, original_prepared)]
    require(bindings[0]['gpu_uuid'] == bindings[1]['gpu_uuid'], 'GPU identity differs; cross-pod ranking refused')
    require(bindings[0]['models_lock_sha256'] and bindings[0]['models_lock_sha256'] == bindings[1]['models_lock_sha256'], 'Pinned model manifest identity differs')
    result = {'schema_version': 1, 'condition': 'headroom16384-separate-from-original4096', 'pair': args.pair, 'runs': list(map(str, roots)), 'source_sha256': sha(__file__),
              'reader_pins': PINS, 'original_reader_sha256': ORIGINAL_READER_SHA, 'cache_helper_sha256': CACHE_SHA, 'bindings': bindings, 'groups': [], 'automatic_promotion': False,
              'scope': 'Separate matched16384 condition, nine frozen groups. Original4096 flags remain unchanged. Same-pod paired output TPS. No new timing formulas. Saved semantic checks are retained, not independently rerun; all caps and missing stages remain visible.'}
    for group in GROUPS:
        sides = [stage(root, inputs, group, bound, modules) for root, inputs, bound in zip(roots, prepared, bindings)]
        row = {'id': group, 'a': sides[0], 'b': sides[1], 'qualified': False, 'qualified_aggregate_ratio_b_over_a': None}
        if all((Path(side['directory']) / 'summary.json').is_file() for side in sides):
            try:
                paired = modules['comparator'].compare(sides[0]['directory'], sides[1]['directory'],
                    server_inputs_a=roots[0] / 'inputs-manifest.json', server_inputs_b=roots[1] / 'inputs-manifest.json',
                    model_manifest=args.model_manifest)
                require(len(paired['pairs']) == 1 and paired['pairs'][0]['id'] == group, 'Comparator group identity differs')
                pair = paired['pairs'][0]
                for request in pair['requests']:
                    for side in ('a', 'b'):
                        request[side].pop('payload', None)
                row.update(comparison=pair, global_comparison_issues=paired['global_comparison_issues'], model_identity=paired['model_alias_identity_proof'])
                row['qualified'] = all(side['qualified'] for side in sides) and pair['comparison_status'] == 'qualified'
                row['qualified_aggregate_ratio_b_over_a'] = pair['qualified_aggregate_phase_ratio_b_over_a'] if row['qualified'] else None
                row['identity'] = [{key: a['hashes'][key] == b['hashes'][key] for key in ('actual_request_bytes', 'reasoning_content_utf8', 'content_utf8')}
                                   for a, b in zip(sides[0].get('requests', []), sides[1].get('requests', []))]
                require(len(row['identity']) == len(pair['requests']) and all(item['actual_request_bytes'] for item in row['identity']), 'Actual request bytes differ or identity coverage incomplete')
            except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RuntimeError, OverflowError) as error:
                row.update(qualified=False, qualified_aggregate_ratio_b_over_a=None, comparison_error=type(error).__name__ + ': ' + str(error))
        result['groups'].append(row)
        if not row['qualified'] and 'comparison' in row:
            comparison = row['comparison']
            comparison['frozen_comparator_status_before_outer_gates'] = comparison['comparison_status']
            comparison['comparison_status'] = 'comparison_unavailable' if row.get('comparison_error') else 'matched_not_qualified'
            comparison['qualified_aggregate_phase_ratio_b_over_a'] = None
            for request in comparison['requests']:
                request['qualified_full_phase_ratio_b_over_a'] = None
                request['qualified_first512_ratio_b_over_a'] = None
                request['frozen_comparator_status_before_outer_gates'] = request['comparison_status']
                request['comparison_status'] = comparison['comparison_status']
    result['qualified_group_count'] = sum(row['qualified'] for row in result['groups'])
    result['notes'] = ['General/code primary phase is all output after first cumulative burst; reasoning interior is secondary.',
        'Whole-request speculative acceptance is never attributed to reasoning or final-output phases.',
        'Natural token lengths/content differ; common-overlap rates are descriptive, not steady-state kernel effects.',
        'Context buckets contain different deterministic facts; only within-bucket paired inputs are held fixed.',
        'Memory is a hard constraint, not a ranking score. No universal winner or cross-pod comparison is inferred.']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pair', choices=PAIRS, required=True)
    for flag in ('a', 'b', 'prepared-a', 'prepared-b', 'original-prepared-a', 'original-prepared-b', 'source-lock', 'cache-helper', 'model-manifest', 'output'):
        parser.add_argument('--' + flag, required=True)
    args = parser.parse_args(); output = Path(args.output)
    require(not output.exists(), 'Preserve existing analysis; choose a fresh output directory')
    result = compare(args)
    # Preserve malformed evidence as explicit unavailable metadata, never NaN JSON.
    binder = load(ROOT / PINS['binder'][0], 'context_json_safety', PINS['binder'][1])
    result = binder.json_safe(result)
    output.mkdir(parents=True)
    (output / 'report.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    lines = ['# Same-pod separate headroom comparison', '', result['scope'], '', 'Raw rates below remain diagnostic unless the paired qualification column contains a ratio.', '',
             '| Group | A / B status | A / B aggregate output TPS | A / B completion tokens by lane | Qualified ratio B/A |', '|---|---|---:|---|---:|']
    for row in result['groups']:
        ratio = row['qualified_aggregate_ratio_b_over_a']
        rates = [row[side].get('aggregate', {}).get('aggregate_active_interval_tps') for side in ('a', 'b')]
        speeds = ' / '.join(f'{value:.3f}' if type(value) in (int, float) else 'unavailable' for value in rates)
        counts = ' / '.join(','.join(str(r.get('completion_tokens')) for r in row[side].get('requests', [])) or 'unavailable' for side in ('a', 'b'))
        ratio_text = f'{ratio:.4f}' if ratio is not None else 'unavailable'
        lines.append(f"| {row['id']} | {row['a']['status']} / {row['b']['status']} | {speeds} | {counts} | {ratio_text} |")
    lines += ['', *result['notes']]
    (output / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps({'groups': 9, 'qualified_groups': result['qualified_group_count']}))


if __name__ == '__main__':
    main()
