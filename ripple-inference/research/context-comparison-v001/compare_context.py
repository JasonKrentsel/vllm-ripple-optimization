"""Offline same-pod context matrix comparison using pinned existing readers."""
import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
LOCK_SHA = '3fa9c3ceb7f3672dbc627b42f5becb9e88d4a85a3ad9c06e074b1509847b7b51'
CONTROLLERS = {
    '6486e6654dd8b7be4786afe20902d42df16e4dca4ffa3ac2839d0ec4407569de': 'GPU-1aaf8f38-ab38-e99b-e8a6-b0d39085b2be',
    '293575b55d3192b1c97986829b42d2802058bc56e6f29f17679f2c2e5e062cb4': 'GPU-24e0b34a-47c3-c754-8cbb-d7e7f8730d6d',
}
PAIRS = {
    'a026-a027': ('candidate-vllm-width15-persistent-026', 'candidate-vllm-width15-prefillfair-027'),
    'b005-b006': ('pod-b-context-width7-control-005', 'pod-b-context-width15-candidate-006'),
}
GROUPS = [f'meaningful-{category}-{context}-c{c}' for context in ('4k', '32k', '64k', '114k')
          for category in ('general', 'coding') for c in (1, 2)]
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


def bind_run(run, prepared, lock_path):
    """Bind archived controller assertions and explicit immutable workload bytes."""
    require(sha(lock_path) == LOCK_SHA, 'Context source lock differs from reviewed release')
    lock = read(lock_path)['files']
    report_path = run / 'context-controller-001/summary.json'
    report = read(report_path)
    code = run / 'context-controller-001/controller.py'
    code_sha = sha(code)
    require(code_sha in CONTROLLERS, 'Unknown owner controller revision')
    gpu = CONTROLLERS[code_sha]
    assigned = [node.value.value for node in ast.parse(code.read_text()).body if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == 'GPU' for target in node.targets)
                and isinstance(node.value, ast.Constant)]
    require(assigned == [gpu], 'Bound controller GPU identity differs')
    require(report['run_id'] == run.name, 'Controller run ID differs')
    require(report['source_lock_sha256'] == LOCK_SHA, 'Controller did not bind reviewed source lock')
    for name, expected in report['bindings_sha256'].items():
        path = (run / name).resolve()
        require(path.parent == run.resolve() and sha(path) == expected, 'Controller input binding differs: ' + name)
    require(report['bindings_sha256'].get('inputs-manifest.json') == sha(run / 'inputs-manifest.json'), 'Original server manifest binding missing')
    require(report['bindings_sha256'].get('config.json') == sha(run / 'config.json'), 'Config binding missing')
    extras = [name for name in report['bindings_sha256'] if name not in ('inputs-manifest.json', 'config.json')]
    require(len(extras) == 1, 'Supplemental input manifest missing or ambiguous')
    supplement = read(run / extras[0]); supplemental_files = manifest_files(supplement)
    prefix = 'context-sweep-v001/'
    for name, expected in {**lock, 'context-matrix-v001/source-lock.json': LOCK_SHA}.items():
        require(supplemental_files.get(prefix + name) == expected, 'Supplement does not bind reviewed source: ' + name)
    require(code_sha in [digest for name, digest in supplemental_files.items() if name.endswith(('run_context_matrix.py', 'pod-b-run-context.py'))], 'Controller source absent from supplement')
    audit_path = prepared / 'prepared-audit.json'; audit = read(audit_path)
    require(sha(audit_path) == report['prepared_audit_sha256'], 'Prepared audit differs from controller binding')
    require(supplemental_files.get('prepared/context-matrix-v001/prepared-audit.json') == sha(audit_path), 'Prepared audit absent from supplement')
    require(audit['groups'] == 16 and audit['requests'] == 24 and audit['cap'] == 4096, 'Unexpected prepared matrix coverage/cap')
    require(set(audit['prepared_sha256']) == {name + '.json' for name in GROUPS} | {'all-prepared.json'}, 'Prepared file-role coverage differs')
    required_sources = {Path(name).name for name in lock if name.startswith('context-matrix-v001/') and name.endswith('.py')}
    require(set(audit['source_sha256']) == required_sources, 'Prepared generator source coverage differs')
    all_prepared = read(prepared / 'all-prepared.json')
    require(isinstance(all_prepared, list) and len(all_prepared) == 16 and {g['id'] for g in all_prepared} == set(GROUPS), 'Prepared group IDs differ')
    for name, digest in audit['prepared_sha256'].items():
        path = (prepared / name).resolve()
        require(path.parent == prepared.resolve() and sha(path) == digest, 'Prepared file changed: ' + name)
        require(supplemental_files.get('prepared/context-matrix-v001/' + name) == digest, 'Prepared source absent from supplement')
        if name != 'all-prepared.json':
            require(read(path) == [g for g in all_prepared if g['id'] + '.json' == name], 'Prepared role payload differs')
    for name, digest in audit['source_sha256'].items():
        require(lock.get('context-matrix-v001/' + name) == digest, 'Prepared generator audit differs from source lock')
    config = read(run / 'config.json')
    require(config['run_id'] == run.name, 'Saved config run ID differs')
    state = read(run / 'state.json')
    require(state['run_id'] == run.name and type(state['sampled_peak_gpu_memory_bytes']) is int
            and 0 < state['sampled_peak_gpu_memory_bytes'] < 70_000_000_000, 'Whole-run guard memory gate unavailable/failed')
    server_files = manifest_files(read(run / 'inputs-manifest.json'))
    reset_source = supplemental_files.get('reset_owned_prefix.py', server_files.get('reset_owned_prefix.py'))
    require(reset_source in RESET_PROOFS, 'Unrecognized bound reset helper revision')
    require(SNAPSHOT_SHA in {server_files.get('snapshot_evidence.py'), supplemental_files.get('snapshot_evidence.py')}, 'Owned snapshot source binding differs')
    return {'pass': True, 'gpu_uuid': gpu, 'gpu_proof': 'Exact bound owner controller checked live UUID before execution; no new GPU query.',
            'controller': report, 'controller_sha256': code_sha, 'config': config,
            'server_sha256': sha(run / 'inputs-manifest.json'), 'supplement_sha256': sha(run / extras[0]),
            'models_lock_sha256': server_files.get('models.lock.json'), 'guard_peak_bytes': state['sampled_peak_gpu_memory_bytes'],
            'prepared_audit_sha256': sha(audit_path), 'tokenizer_sha256': audit['tokenizer_sha256'],
            'reset_driver_sha256': reset_source, 'reset_ownership_proof_scope': RESET_PROOFS[reset_source]}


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
    reset_dir = run / ('prefix-reset-' + group)
    reset = read(reset_dir / 'summary.json')
    require(reset.get('pass') is True and reset.get('reset_confirmed') is True and reset['run_id'] == run.name
            and reset['label'] == group and reset['helper_sha256'] == CACHE_SHA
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
    after_dir = run / ('evidence-after-' + group)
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
    directory = run / ('context-v001-' + group)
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
                and evidence.get('server_prompt_matches_local') is True and request['max_tokens'] == 4096)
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
    bindings = [bind_run(root, inputs, Path(args.source_lock)) for root, inputs in zip(roots, prepared)]
    require(bindings[0]['gpu_uuid'] == bindings[1]['gpu_uuid'], 'GPU identity differs; cross-pod ranking refused')
    require(bindings[0]['models_lock_sha256'] and bindings[0]['models_lock_sha256'] == bindings[1]['models_lock_sha256'], 'Pinned model manifest identity differs')
    result = {'schema_version': 1, 'pair': args.pair, 'runs': list(map(str, roots)), 'source_sha256': sha(__file__),
              'reader_pins': PINS, 'cache_helper_sha256': CACHE_SHA, 'bindings': bindings, 'groups': [], 'automatic_promotion': False,
              'scope': 'Same-pod paired output TPS. No new timing formulas. Saved semantic checks are retained, not independently rerun; all caps and missing stages remain visible.'}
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
    for flag in ('a', 'b', 'prepared-a', 'prepared-b', 'source-lock', 'cache-helper', 'model-manifest', 'output'):
        parser.add_argument('--' + flag, required=True)
    args = parser.parse_args(); output = Path(args.output)
    require(not output.exists(), 'Preserve existing analysis; choose a fresh output directory')
    result = compare(args)
    # Preserve malformed evidence as explicit unavailable metadata, never NaN JSON.
    binder = load(ROOT / PINS['binder'][0], 'context_json_safety', PINS['binder'][1])
    result = binder.json_safe(result)
    output.mkdir(parents=True)
    (output / 'report.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    lines = ['# Same-pod context comparison', '', result['scope'], '', 'Raw rates below remain diagnostic unless the paired qualification column contains a ratio.', '',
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
    print(json.dumps({'groups': 16, 'qualified_groups': result['qualified_group_count']}))


if __name__ == '__main__':
    main()
