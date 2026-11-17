"""Final saved protocol/capacity/memory review; no answer evaluation or inference."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
WORKSPACE = next(p.parent for p in HERE.parents if p.name == 'outputs')
BASE = WORKSPACE / 'work/archive028-validation'
RUN = BASE / 'runs/candidate-vllm-final-width15-028'


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest_path = WORKSPACE / 'work/028-validation-checkpoint-manifest.json'
    manifest = read(manifest_path)
    assert len(manifest['files']) == 359
    for record in manifest['files']:
        path = BASE / record['path']
        assert path.stat().st_size == record['bytes']
        assert sha(path) == record['sha256']
    state, config = read(RUN / 'state.json'), read(RUN / 'config.json')
    assert state['phase'] == 'ready' and state['max_runtime_seconds'] is None
    assert config['max_runtime_seconds'] is None
    assert state['memory_limit_bytes'] == config['memory_limit_bytes'] == 70000000000
    samples = [json.loads(line) for line in (RUN / 'gpu-telemetry.jsonl').read_text().splitlines() if line]
    assert samples and all(type(s['used_bytes']) is int for s in samples)
    for sample in samples:
        assert sample['used_bytes'] == max(sample['nvml_used_bytes'], sample['nvml_total_minus_free_bytes'])
        assert sample['used_bytes'] < 70000000000
    peak = max(s['used_bytes'] for s in samples)
    assert peak == state['sampled_peak_gpu_memory_bytes'] == 68613373952
    assert all(a['unix_time'] <= b['unix_time'] for a, b in zip(samples, samples[1:]))
    source = WORKSPACE / 'outputs/worktrees/benchmark-validation/ripple-inference/bench-v3-r4-isinstance'
    assert sha(source / 'capacity_evidence.py') == 'f021bf2f86065029369f521d57d1ec4fa16efeebc205ca46a8e79b19fb20a87f'
    sys.path.insert(0, str(source))
    spec = importlib.util.spec_from_file_location('review_capacity', source / 'capacity_evidence.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    capacity_samples = [json.loads(line) for line in (RUN / 'capacity/telemetry.jsonl').read_text().splitlines() if line]
    capacity = module.audit(read(RUN / 'capacity/summary.json'), capacity_samples)
    assert capacity == read(RUN / 'capacity/capacity-evidence.json')
    assert capacity['strict_sampled_overlap_gate_pass'] is True
    assert capacity['running_samples_inside_decode_intersection'] == 55
    prompts = capacity['server_prompt_tokens']
    assert prompts == [128992, 128991] and capacity['server_completion_tokens'] == [2048, 2048]
    assert all(p + 2048 <= 131072 for p in prompts)
    requests = [read(RUN / 'capacity' / ('request_' + str(i)) / 'request.json') for i in range(2)]
    assert requests[0]['messages'] != requests[1]['messages']
    features = {}
    quick = read(RUN / 'parser-quick/summary.json')
    assert all(c['pass'] is True for c in quick['native_smoke']['checks'])
    features['ordinary_checks'] = quick['native_smoke']['checks']
    for stage in ('parser-quick', 'parser-natural'):
        report = read(RUN / stage / 'summary.json')
        features[stage] = []
        for result in report['results']:
            checks = result['checks']
            assert checks['normal_finish'] and checks['streamed_reasoning']
            assert checks['actual_prompt_and_reserved_window'] and checks['active_verified_speculation']
            metrics = result['metrics']
            assert metrics['saw_done'] is True and metrics['error'] is None
            assert metrics['speculative_decoding']['num_spec_steps'] > 0
            features[stage].append({'id': result['id'], 'protocol_checks': {
                k: v for k, v in checks.items() if k != 'strict_correct_final_json'},
                'server_reasoning_tokens': result['server_reasoning_tokens'],
                'speculation_steps': metrics['speculative_decoding']['num_spec_steps']})
    history = read(RUN / 'reasoning-history/report.json')
    comparable = [c for c in history['cases'] if c['alias'] == 'compat_both']
    assert len(comparable) == 4 and all(c['pass'] is True for c in comparable)
    assert history['generation_requests_sent'] == 0
    report = {'scope': 'Protocol/source/dual-capacity/whole-device memory only. No answer oracle, agentic grading or further inference.',
              'checkpoint_manifest_sha256': sha(manifest_path), 'archive_transport_sha256': manifest['archive_sha256'],
              'all359_file_hashes_verified': True, 'guard_ready_and_persistent': True,
              'supervisor_pid': state['supervisor_pid'], 'server_pid': state['server_pid'],
              'guard_samples': len(samples), 'peak_bytes': peak,
              'maximum_guard_sample_gap_seconds': max(b['unix_time']-a['unix_time'] for a,b in zip(samples,samples[1:])),
              'capacity_recomputed_identical': capacity,
              'capacity_overlap_seconds': capacity['decode_intersection_unix'][1]-capacity['decode_intersection_unix'][0],
              'features': features, 'reasoning_history_comparable_cases_pass': True,
              'reasoning_history_scope': 'Tokenize-rendering only; legacy alias-only diagnostics are not chat-retention failures.',
              'actual72gb_tested': False,
              'limitations': 'Sampled evidence cannot exclude shorter memory peaks or pauses within decode intervals. Answer grades are retained separately as annotations under current user policy.'}
    (HERE / '028-RUNTIME-REVIEW.json').write_bytes((json.dumps(report, indent=2)+'\n').encode())
    print(json.dumps({'all359_verified':True,'peak_bytes':peak,'capacity_overlap_seconds':report['capacity_overlap_seconds'],
                      'running_samples':55,'features_pass':True,'actual72gb_tested':False}))


if __name__ == '__main__':
    main()
