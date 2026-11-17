"""Offline equal replay of all context coding slots; original artifacts untouched."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = {'a026': 'candidate-vllm-width15-persistent-026', 'a027': 'candidate-vllm-width15-prefillfair-027',
        'b005': 'pod-b-context-width7-control-005', 'b006': 'pod-b-context-width15-candidate-006'}
READER_PINS = {'original': ('research/context-comparison-v001/compare_context.py', '8d17b294cd3f5292e4deea454e8d5f26b50a1e6155c5aa008bbc83cbcccba624'),
               'headroom': ('research/context-headroom-comparison-v001/compare_headroom.py', '3443df94acd82038dab7c907974b33fb21843846d39582c0663f51cfd73e4b03')}
NEW_WORKER_SHA = '7b45e098ddadcf0b71ad50794331aca42be9939d70dfa4efe67b8673f5d4e011'
NEW_ORACLE_SHA = 'c5e4719f43d87c82f0872ee21072ec078b5b19083849dcdc134bb8dbcd7479f3'
LOCK_SHA = '3fa9c3ceb7f3672dbc627b42f5becb9e88d4a85a3ad9c06e074b1509847b7b51'
SEMANTIC_STRICT_ERRORS = {'Strict group is not literally eligible',
                          'Strict lane eligibility, reconciliation, errors or phase contradicts pass'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def load(path, name, expected):
    if sha(path) != expected:
        raise ValueError('Pinned source changed: ' + str(path))
    sys.path.insert(0, str(Path(path).parent))
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result


def verify_fixtures(lock, root=ROOT, here=HERE):
    original = root / 'context-matrix-v001/context_fixtures.py'
    if sha(original) != lock['context-matrix-v001/context_fixtures.py']:
        raise ValueError('Original96-case fixture source changed')
    if (here / 'context_fixtures.py').read_bytes() != original.read_bytes():
        raise ValueError('Candidate96-case fixture source changed')


def supplement_gate(stage, records, binder):
    """Replace only saved semantic eligibility; independently retain all other gates."""
    errors = []
    def gate(value, reason):
        if not value:
            errors.append(reason)
    gate(not stage.get('errors'), 'Stage evidence errors')
    recovered = any(record.get('old_oracle', {}).get('pass') is False
                    and record.get('new_oracle', {}).get('pass') is True for record in records)
    gate(recovered or stage.get('qualified') is True,
         'Unchanged outcomes cannot promote an originally unqualified stage')
    gate(stage.get('memory', {}).get('pass') is True, 'Memory gate failed')
    gate(stage.get('telemetry', {}).get('no_observed_preemptions_or_retractions') is True, 'Interruption evidence failed')
    cache = stage.get('cache') or {}
    gate(cache.get('pass') is True and cache.get('benchmark_returncode') in (0, 1) and cache.get('strict_returncode') in (0, 1), 'Cache/control evidence failed')
    strict = stage.get('strict') or {}
    gate(set(strict.get('errors', ['missing'])) <= SEMANTIC_STRICT_ERRORS, 'Strict binding has nonsemantic errors')
    groups = strict.get('groups') or []
    gate(len(groups) == 1 and groups[0].get('id') == stage['group'], 'Strict group binding unavailable')
    if len(groups) == 1:
        gate(type(groups[0].get('strict_speed_ranking_eligible')) is bool
             and type(groups[0].get('original_speed_ranking_eligible')) is bool,
             'Strict group semantic eligibility is malformed')
        gate(len(groups[0].get('requests', [])) == len(records), 'Strict lane coverage missing')
        for lane in groups[0].get('requests', []):
            gate(type(lane.get('strict_accounting_eligible')) is bool and lane.get('errors') == []
                 and lane.get('final_usage_reconciled') is True and lane.get('phase') == 'post_first_burst', 'Strict lane accounting or phase failed')
            rate = lane.get('measured_phase') or {}
            gate(rate.get('available') is True and rate.get('fixed_window_complete') is True and binder.finite(rate.get('tokens_per_second'), True), 'Strict measured phase failed')
    requests = stage.get('requests') or []
    gate(len(records) == len(requests) and bool(records), 'Revalidation lane coverage missing')
    for request, record in zip(requests, records):
        gate(record.get('status') == 'evaluated_natural' and record.get('old_pass_reproduced') is True, 'Original semantic result not reproduced')
        new = record.get('new_oracle') or {}
        gate(new.get('pass') is True and new.get('integer_output_contract_pass') is True
             and len((new.get('tests') or {}).get('cases', [])) == 96, 'New96-case strict integer semantic gate failed')
        if record.get('old_oracle', {}).get('pass') is not True and new.get('pass') is True:
            gate((record['old_oracle'].get('tests') or {}).get('error') == 'ValueError: Calls must target safe builtins or declared exercise functions', 'Changed pass is not the documented missing-builtin rejection')
        gate(record.get('transport_complete') is True and record.get('source_identity_pass') is True, 'Response transport/source identity failed')
        gate(not request.get('artifact_issues') and request.get('finish_reason') == 'stop' and request.get('forced_length') is False,
             'Request evidence/finish failed')
        gate(request.get('context_count_pass') is True and request.get('controller_time_scope_pass') is True
             and request.get('strict_final_reconciled') is True and request.get('strict_counter_errors') == [], 'Context/time/strict reconciliation failed')
        gate(binder.valid_phase(request) and request.get('primary_first512', {}).get('available') is True, 'Measured phase/512 coverage failed')
    aggregate = stage.get('aggregate') or {}
    gate(aggregate.get('available') is True and binder.finite(aggregate.get('aggregate_active_interval_tps'), True), 'Aggregate output evidence failed')
    gate(len(requests) == 1 or binder.finite(aggregate.get('all_request_phase_overlap_s'), True), 'C2 output overlap failed')
    return {'pass': not errors, 'errors': list(dict.fromkeys(errors)),
            'scope': 'Supplemental semantic coverage only. Original quality/strict/return codes remain unchanged; no new timing formulas or paired speedup.'}


def invoke(oracle, task_id, content, finish, scratch):
    try:
        return oracle.check(task_id, content, finish, scratch)
    except (OSError, ValueError, TypeError, KeyError) as error:
        return {'pass': False, 'status': 'controlled_error', 'reason': type(error).__name__ + ': ' + str(error)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in (*RUNS, 'original-prepared', 'headroom-prepared', 'source-lock', 'cache-helper', 'output'):
        parser.add_argument('--' + flag, required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Preserve prior supplemental evaluation')
    if sha(args.source_lock) != LOCK_SHA:
        raise ValueError('Exact original source lock differs')
    lock = read(args.source_lock)['files']
    verify_fixtures(lock)
    old = load(ROOT / 'context-matrix-v001/oracle.py', 'invoice_old_oracle', lock['context-matrix-v001/oracle.py'])
    new = load(HERE / 'oracle.py', 'invoice_isinstance_oracle', NEW_ORACLE_SHA)
    if sha(HERE / 'tool_worker.py') != NEW_WORKER_SHA or (HERE / 'context_fixtures.py').read_bytes() != (ROOT / 'context-matrix-v001/context_fixtures.py').read_bytes():
        raise ValueError('Worker or unchanged96-case fixture identity differs')
    readers = {name: load(ROOT / path, 'invoice_' + name, digest) for name, (path, digest) in READER_PINS.items()}
    modules = readers['original'].readers(args.cache_helper)
    args.output.mkdir(parents=True)
    slots, groups, bindings = [], [], {}
    for key, expected_run in RUNS.items():
        run = getattr(args, key).resolve()
        if run.name != expected_run:
            raise ValueError('Unexpected archive run ID')
        final = (run / 'state.json').is_file() and read(run / 'state.json').get('phase') == 'server_exited' and read(run / 'state.json').get('exit_code') == 0
        for condition, reader in readers.items():
            prepared = args.original_prepared if condition == 'original' else args.headroom_prepared
            selected = [group for group in reader.GROUPS if group.startswith('meaningful-coding-')]
            bound = None
            if final:
                bound = reader.bind_run(run, prepared, args.source_lock) if condition == 'original' else reader.bind_run(run, prepared, args.source_lock, args.original_prepared)
                bindings[key + '/' + condition] = bound
            for group in selected:
                prepared_group = read(prepared / (group + '.json'))[0]
                stage = reader.stage(run, prepared, group, bound, modules) if final else None
                stage_records = []
                for lane, planned in enumerate(prepared_group['requests']):
                    record = {'run': key, 'run_id': expected_run, 'condition': condition, 'group': group, 'lane': lane,
                              'status': 'missing_or_not_final_archive' if not final else 'missing_response', 'old_quality_pass': None}
                    if stage:
                        directory = Path(stage['directory']) / group / ('request_' + str(lane))
                        if (directory / 'response.json').is_file():
                            response = read(directory / 'response.json'); payload = read(directory / 'request.json')
                            metrics = response['metrics']; finish = metrics.get('finish_reason')
                            # Use the exact ordinal lane after proving stage coverage; same-prompt lanes must never be collapsed.
                            saved = stage.get('requests', [])[lane] if lane < len(stage.get('requests', [])) else None
                            record.update(finish_reason=finish, old_quality=saved.get('quality') if saved else None,
                                          old_quality_pass=(saved.get('quality') or {}).get('pass') if saved else None,
                                          source_sha256={name: sha(directory / name) for name in ('response.json', 'request.json', 'stream.jsonl')},
                                          content_sha256=hashlib.sha256((response['message'].get('content') or '').encode()).hexdigest())
                            record['source_identity_pass'] = bool(saved and payload.get('messages') == planned['messages'] and payload.get('max_tokens') == planned['max_tokens']
                                                                 and saved.get('task_definition_sha256') == modules['comparator'].fingerprint(planned['task']))
                            record['transport_complete'] = bool(metrics.get('saw_done') and not metrics.get('error') and finish == 'stop')
                            if finish == 'stop':
                                record['status'] = 'evaluated_natural'
                                scratch = args.output / key / condition / group / ('lane_' + str(lane)); scratch.mkdir(parents=True)
                                content = response['message'].get('content') or ''
                                record['old_oracle'] = invoke(old, planned['task']['id'], content, finish, scratch)
                                record['new_oracle'] = invoke(new, planned['task']['id'], content, finish, scratch)
                                record['old_pass_reproduced'] = record['old_oracle'].get('pass') is record['old_quality_pass']
                                (scratch / 'evaluation.json').write_text(json.dumps(record, indent=2, allow_nan=False) + '\n')
                            else:
                                record['status'] = 'capped_inconclusive' if finish == 'length' else 'non_natural_inconclusive'
                    slots.append(record); stage_records.append(record)
                if stage:
                    supplemental = supplement_gate(stage, stage_records, modules['binder'])
                    groups.append({'run': key, 'condition': condition, 'group': group, 'original_qualified': stage['qualified'],
                                   'supplemental_semantic_qualification': supplemental,
                                   'unchanged_generation_metrics': {'aggregate': stage.get('aggregate'), 'overlap': stage.get('overlap')},
                                   'original_stage_evidence': stage})
    if len(slots) != 76:
        raise ValueError('Expected19 context coding slots per configuration; missing slots must stay explicit')
    result = {'scope': 'Offline versioned isinstance-only supplemental evaluation. No live source edits, fixture edits or original flag replacement. No paired/cross-pod speedup.',
              'analysis_sha256': sha(__file__), 'worker_sha256': NEW_WORKER_SHA, 'oracle_sha256': NEW_ORACLE_SHA,
              'python': sys.version, 'runtime_limit': 'Local isolated CPython subprocesses; Windows uses parent timeout, Linux additionally retains original resource limits.',
              'expected_slots': 76, 'evaluated_natural_slots': sum(s['status'] == 'evaluated_natural' for s in slots),
              'coverage_status_counts': {status: sum(s['status'] == status for s in slots) for status in sorted({s['status'] for s in slots})},
              'slots': slots, 'groups': groups, 'bindings': bindings}
    (args.output / 'revalidation.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps({key: result[key] for key in ('expected_slots', 'evaluated_natural_slots', 'coverage_status_counts')}))


if __name__ == '__main__':
    main()
