"""Read completed utility stages; checkpoint evidence is not final run qualification."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
READER_SHA = '8d17b294cd3f5292e4deea454e8d5f26b50a1e6155c5aa008bbc83cbcccba624'
RUNS = ('candidate-vllm-width15-persistent-026', 'candidate-vllm-width15-prefillfair-027')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def main():
    parser = argparse.ArgumentParser()
    for flag in ('a', 'b', 'cache-helper', 'model-manifest', 'output'):
        parser.add_argument('--' + flag, required=True, type=Path)
    args = parser.parse_args()
    roots = (args.a.resolve(), args.b.resolve())
    if tuple(root.name for root in roots) != RUNS or args.output.exists():
        raise ValueError('Require exact same-A run IDs and a fresh output directory')
    path = ROOT / 'research/context-comparison-v001/compare_context.py'
    if sha(path) != READER_SHA:
        raise ValueError('Reviewed reader changed')
    spec = importlib.util.spec_from_file_location('a_utility_reviewed_reader', path)
    reader = importlib.util.module_from_spec(spec); spec.loader.exec_module(reader)
    modules = reader.readers(args.cache_helper)
    directories = [root / 'coding-short-c1-cap16384' for root in roots]
    pair = modules['comparator'].compare(*directories, server_inputs_a=roots[0] / 'inputs-manifest.json',
        server_inputs_b=roots[1] / 'inputs-manifest.json', model_manifest=args.model_manifest)
    lanes = []
    for root, directory in zip(roots, directories):
        current = modules['comparator'].load_run(directory)
        if current['issues'] or len(current['planned']) != 1:
            raise ValueError('Completed utility input/measurement evidence unavailable')
        group = next(iter(current['planned']))
        evidence = modules['comparator'].request_evidence(current, group, 0, 1024)
        folder = directory / group / 'request_0'
        response, request = read(folder / 'response.json'), read(folder / 'request.json')
        strict = modules['strict'].analyze_stream(folder / 'stream.jsonl', response['metrics']['completion_tokens'], 512, request['max_tokens'])
        binding = modules['binder'].find_strict(directory)
        lanes.append({'run_id': root.name, 'directory': str(directory),
            'top_state_present': (root / 'state.json').is_file(),
            'strict_binding': binding, 'strict_final_reconciled': strict['final_usage_reconciled'], 'counter_errors': strict['counter_errors'],
            'quality': evidence['quality'], 'finish_reason': evidence['finish_reason'], 'completion_tokens': evidence['completion_tokens'],
            'prompt_tokens': evidence['prompt_tokens'], 'max_output_tokens': evidence['max_output_tokens'],
            'output_post_first_burst': strict['post_first_burst'], 'reasoning_inner': strict['reasoning_inner'],
            'whole_request_speculation': evidence['speculation'], 'stage_memory': modules['comparator'].run_memory(current),
            'source_sha256': {name: sha(folder / name) for name in ('request.json', 'response.json', 'stream.jsonl')},
            'output_identity': {key: hashlib.sha256((response['message'].get(key) or '').encode()).hexdigest() for key in ('content', 'reasoning_content')},
            'controller_summary_sha256': sha(root / 'coding-budget16384-controller/summary.json'),
            'controller_snapshot_scope': 'Completed utility controller retained; no final run/cache qualification is asserted here.'})
    for group in pair['pairs']:
        for request in group['requests']:
            for side in ('a', 'b'):
                request[side].pop('payload', None)
    result = {'scope': 'Same-A completed natural utility stages only; A027 checkpoint lacks final state. No final context/capacity/heldout qualification or automatic promotion.',
              'source_sha256': sha(__file__), 'reader_sha256': READER_SHA, 'lanes': lanes,
              'exact_request_bytes_equal': lanes[0]['source_sha256']['request.json'] == lanes[1]['source_sha256']['request.json'],
              'reasoning_bytes_equal': lanes[0]['output_identity']['reasoning_content'] == lanes[1]['output_identity']['reasoning_content'],
              'final_answer_bytes_equal': lanes[0]['output_identity']['content'] == lanes[1]['output_identity']['content'],
              'frozen_input_comparison': pair,
              'acceptance_scope': 'All speculative counters are whole-request counts, never reasoning-phase acceptance.'}
    args.output.mkdir(parents=True)
    (args.output / 'utility.json').write_bytes((json.dumps(result, indent=2, allow_nan=False) + '\n').encode())
    print(json.dumps({'exact_request_bytes_equal': result['exact_request_bytes_equal'],
        'lanes': [{key: lane[key] for key in ('run_id', 'completion_tokens', 'reasoning_inner')} for lane in lanes]}))


if __name__ == '__main__':
    main()
