"""Independent single-run inventories; deliberately no cross-pod ratios."""
import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
PINS = {
    'original': ('research/context-comparison-v001/compare_context.py', '8d17b294cd3f5292e4deea454e8d5f26b50a1e6155c5aa008bbc83cbcccba624'),
    'headroom': ('research/context-headroom-comparison-v001/compare_headroom.py', '3443df94acd82038dab7c907974b33fb21843846d39582c0663f51cfd73e4b03'),
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def load(name):
    relative, expected = PINS[name]; path = ROOT / relative
    if sha(path) != expected:
        raise ValueError('Reviewed reader differs')
    spec = importlib.util.spec_from_file_location('inventory_' + name, path)
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result


def classify(rows):
    return {'groups': len(rows), 'eligible_groups': sum(row['qualified'] for row in rows),
            'cap_containing_groups': [row['group'] for row in rows if any(r.get('truncated') for r in row.get('requests', []))],
            'natural_quality_failure_groups': [row['group'] for row in rows if any(r.get('finish_reason') == 'stop' and r.get('quality', {}).get('pass') is not True for r in row.get('requests', []))],
            'evidence_errors': [{'group': row['group'], 'errors': row['errors']} for row in rows if row.get('errors')],
            'note': 'Cap and natural-failure lists can overlap if a C2 pair contains both. Eligibility is per whole group, not a pooled suite score.'}


def concise_failure(request):
    quality = request.get('quality') or {}
    oracle = quality.get('oracle') or {}
    tests = oracle.get('tests') or {}
    return {'status': quality.get('status'), 'natural_finish': request.get('finish_reason'),
            'classification': request.get('failure_inspection', {}).get('classification'),
            'oracle_reason': oracle.get('reason'), 'worker_error': tests.get('error'),
            'integer_contract_pass': oracle.get('integer_output_contract_pass'),
            'failed_executable_cases': sum(case.get('pass') is not True for case in tests.get('cases', [])),
            'total_executable_cases': len(tests.get('cases', []))}


def inspect_failures(row):
    """Inspect final program syntax only; never execute model-generated code."""
    for lane, request in enumerate(row.get('requests', [])):
        if request.get('quality', {}).get('pass') is True:
            continue
        tests = (request.get('quality', {}).get('oracle') or {}).get('tests') or {}
        if request.get('finish_reason') != 'stop':
            classification = 'truncation_inconclusive'
        elif tests.get('error'):
            classification = 'restricted_worker_rejection'
        else:
            classification = 'executed_program_or_answer_failed'
        details = {'classification': classification, 'source_scope': 'Final answer syntax and saved checker results only; no generated-code execution.'}
        if row['group'].startswith('meaningful-coding-') and request.get('finish_reason') == 'stop':
            response = read(Path(row['directory']) / row['group'] / ('request_' + str(lane)) / 'response.json')
            code = (response['message'].get('content') or '').strip()
            if code.startswith('```python\n') and code.endswith('```'):
                code = code[len('```python\n'):-3].strip()
            try:
                tree = ast.parse(code)
                calls = sorted({node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)})
                details['named_calls'] = calls
                if tests.get('error') == 'ValueError: Calls must target safe builtins or declared exercise functions' and calls == ['isinstance']:
                    details['classification'] = 'isinstance_evaluator_coverage_unresolved'
                    details['note'] = 'The prompt permits safe builtins without enumerating them; isinstance is omitted by the frozen worker. No correctness pass is inferred.'
            except SyntaxError:
                details['syntax_parse_failed'] = True
        errors = sorted({case.get('error') for case in tests.get('cases', []) if case.get('error')})
        if errors:
            details['saved_case_error_types'] = errors
        request['failure_inspection'] = details


def render(report):
    lines = ['# ' + report['run_id'] + ' single-run evidence', '', report['scope'], '',
             f"Final guard: `{report['final_state']['phase']}`, exit `{report['final_state'].get('exit_code')}`, peak `{report['final_state']['sampled_peak_gpu_memory_bytes']}` bytes. Memory is a constraint, not a speed score."]
    def number(value):
        return f'{value:.2f}' if type(value) in (int, float) else 'unavailable'
    for condition, data in report['conditions'].items():
        counts = data['counts']
        lines += ['', '## ' + condition, '', f"Eligible groups: {counts['eligible_groups']}/{counts['groups']}. All failed/capped groups remain below. Raw rates in an ineligible row are diagnostic only.", '',
                  '| Group | Gate | Prompt / output tokens by lane | Output TPS by lane | Reasoning-only TPS by lane | Aggregate output TPS | TTFT s by lane |',
                  '|---|---|---|---|---|---:|---|']
        for row in data['groups']:
            requests = row.get('requests', [])
            tokens = '; '.join(f"{r.get('prompt_tokens')}/{r.get('completion_tokens')}" for r in requests)
            outputs = ' / '.join(number(r.get('primary_full', {}).get('tokens_per_second')) for r in requests)
            reasoning = ' / '.join(number(r.get('secondary_reasoning', {}).get('tokens_per_second')) for r in requests)
            ttft = ' / '.join(number(r.get('ttft_s')) for r in requests)
            lines.append(f"| {row['group']} | {row['status']} | {tokens} | {outputs} | {reasoning} | {number(row.get('aggregate', {}).get('aggregate_active_interval_tps'))} | {ttft} |")
        lines += ['', 'Failures are classified by the saved frozen semantic checker; this report does not execute generated code again.']
        for row in data['groups']:
            for lane, request in enumerate(row.get('requests', [])):
                if request.get('quality', {}).get('pass') is not True:
                    failure = concise_failure(request)
                    lines.append(f"- {row['group']} lane{lane}: `{failure['classification']}`, finish `{failure['natural_finish']}`, output `{request.get('completion_tokens')}`; saved executable failures `{failure['failed_executable_cases']}/{failure['total_executable_cases']}`. Original quality flag remains `{failure['status']}`.")
        if any(r.get('failure_inspection', {}).get('classification') == 'isinstance_evaluator_coverage_unresolved' for row in data['groups'] for r in row.get('requests', [])):
            lines += ['', 'An `isinstance` rejection is an unresolved evaluator-coverage case: the prompt permits safe builtins without listing the restricted worker set. It is not a demonstrated wrong answer, and no pass is granted here. A separately versioned equal revalidation would be needed.']
    utility = report['separate_utility_diagnostic']
    lines += ['', '## Separate utility diagnostic', '',
              f"Saved quality pass `{utility['quality_pass']}`, strict raw-stream binding `{utility['strict_binding_pass']}`, completion `{utility['completion_tokens']}`, observed output TPS `{number(utility['output_tps'])}`. This is the older utility workload with its own 16,384 cap, not a distributed-context group or a cross-pod comparison.", '',
              'Per-request whole-stream draft counts, acceptance denominators, first512 windows, exact request/output hashes, C2 span overlap and common-overlap rates remain in JSON. Request-wide acceptance is not reasoning-phase acceptance. All output TPS uses frozen cumulative-count generation intervals; response/task wall time is not substituted.', '',
              'Single trials can differ in natural output length and content. These inventories establish evidence for each run separately. Same-pod counterparts must be compared later with exact matching conditions; no cross-pod ratio or universal winner is inferred.']
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('a026', 'b005', 'original-prepared', 'headroom-prepared', 'source-lock', 'cache-helper', 'output'):
        parser.add_argument('--' + flag, required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Preserve prior report; choose fresh output')
    readers = {name: load(name) for name in PINS}; modules = readers['original'].readers(args.cache_helper)
    args.output.mkdir(parents=True)
    index = []
    for run in (args.a026.resolve(), args.b005.resolve()):
        report = {'run_id': run.name, 'run_directory': str(run), 'analysis_sha256': sha(__file__), 'reader_pins': PINS,
                  'scope': 'Final stopped archive, single-run validation only. No cross-pod ranking and no replacement of original cap results.',
                  'final_state': read(run / 'state.json'), 'conditions': {}}
        if report['final_state']['phase'] != 'server_exited' or report['final_state'].get('exit_code') != 0:
            raise ValueError('Expected clean final stopped archive')
        for name, reader in readers.items():
            prepared = args.original_prepared if name == 'original' else args.headroom_prepared
            bound = reader.bind_run(run, prepared, args.source_lock) if name == 'original' else reader.bind_run(run, prepared, args.source_lock, args.original_prepared)
            rows = [reader.stage(run, prepared, group, bound, modules) for group in reader.GROUPS]
            for row in rows:
                inspect_failures(row)
            report['conditions'][name] = {'binding': bound, 'counts': classify(rows), 'groups': rows}
        utility = run / 'coding-short-c1-cap16384'; saved = read(utility / 'summary.json')['groups'][0]['requests'][0]
        strict = modules['binder'].find_strict(utility)
        report['separate_utility_diagnostic'] = {'summary_sha256': sha(utility / 'summary.json'),
            'quality_pass': saved['quality']['pass'], 'strict_binding_pass': strict['pass'], 'completion_tokens': saved['metrics']['completion_tokens'],
            'output_tps': saved['primary_phase_tps'], 'scope': 'Saved older utility diagnostic plus rebound strict raw stream; separate from context/cache qualification.'}
        folder = args.output / run.name; folder.mkdir()
        (folder / 'report.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
        (folder / 'README.md').write_text(render(report), encoding='utf-8')
        index.append({'run_id': run.name, 'guard_peak_bytes': report['final_state']['sampled_peak_gpu_memory_bytes'],
                      'conditions': {name: data['counts'] for name, data in report['conditions'].items()}, 'report_sha256': sha(folder / 'report.json')})
    (args.output / 'index.json').write_text(json.dumps({'scope': 'Independent single-run summaries only; no cross-pod rates/ratios.', 'runs': index}, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(index, indent=2))


if __name__ == '__main__':
    main()
