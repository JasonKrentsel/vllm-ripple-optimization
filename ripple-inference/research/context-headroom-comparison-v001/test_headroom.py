"""CPU-only archive reader tests; synthetic metadata is never a measured result."""
import argparse
import copy
import json
from pathlib import Path
import tempfile
import unittest

import compare_headroom as reader


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='utf-8')


class HeadroomReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Existing reviewed original bytes; normalized Git copy is deliberately not accepted.
        outputs = next(parent for parent in reader.ROOT.parents if parent.name == 'outputs')
        cls.modules = reader.readers(outputs / 'benchmark/cache-control-v002/run_cold_stage.py')

    def test_cross_pod_pair_refused_before_any_archive_read(self):
        args = argparse.Namespace(a='candidate-vllm-width15-persistent-026', b='pod-b-context-width15-candidate-006', pair='a026-a027')
        with self.assertRaisesRegex(ValueError, 'same-pod'):
            reader.compare(args)

    def test_exact_outer_cap_override_only(self):
        original = [{'requests': [{'messages': [{'role': 'user', 'content': 'bound task'}], 'seed': 42,
                     'task': {'max_tokens': 4096}, 'local_prompt_tokens': 114687, 'max_tokens': 4096}]}]
        changed = copy.deepcopy(original); changed[0]['requests'][0]['max_tokens'] = 16384
        reader.verify_outer_cap_only(original, changed)
        for key, value in [('messages', [{'role': 'user', 'content': 'different'}]), ('seed', 43), ('task', {'max_tokens': 16384})]:
            invalid = copy.deepcopy(changed); invalid[0]['requests'][0][key] = value
            with self.assertRaisesRegex(ValueError, 'beyond the outer'):
                reader.verify_outer_cap_only(original, invalid)

    def test_wrong_cap_or_window_refused(self):
        original = [{'requests': [{'local_prompt_tokens': 114687, 'max_tokens': 4096}]}]
        changed = copy.deepcopy(original); changed[0]['requests'][0]['max_tokens'] = 8192
        with self.assertRaisesRegex(ValueError, 'outer cap'):
            reader.verify_outer_cap_only(original, changed)
        changed[0]['requests'][0].update(max_tokens=16384, local_prompt_tokens=114689)
        with self.assertRaisesRegex(ValueError, 'exceeds window'):
            reader.verify_outer_cap_only(original, changed)

    def test_unknown_controller_revision_refused(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            run = Path(temporary) / 'mock-run'; folder = run / 'context-controller-001'; folder.mkdir(parents=True)
            save(folder / 'summary.json', {})
            (folder / 'controller.py').write_text('GPU="GPU-mock"\n')
            with self.assertRaisesRegex(ValueError, 'Unknown owner controller'):
                reader.bind_run(run, Path(temporary), reader.ROOT / 'context-matrix-v001/source-lock.json', Path(temporary))

    def test_manifest_duplicate_paths_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            reader.manifest_files({'files': [{'path': 'x', 'sha256': 'a'}, {'path': 'x', 'sha256': 'b'}]})

    def test_absent_stage_retained_as_incomplete(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            row = reader.stage(Path(temporary), Path(temporary), reader.GROUPS[0], {}, self.modules)
            self.assertEqual(row['status'], 'missing_or_incomplete')
            self.assertFalse(row['qualified'])

    def fixture(self, root):
        cache = self.modules['cache']; group = reader.GROUPS[0]; run = root / 'mock-run'; run.mkdir()
        state = {'run_id': run.name, 'phase': 'ready', 'sampled_peak_gpu_memory_bytes': 69_000_000_000, 'supervisor_pid': 11, 'server_pid': 12}
        steps = [{'name': name, 'started_unix': i * 10, 'finished_unix': i * 10 + 5,
                  'returncode': 0, 'state_before': state.copy(), 'state_after': state.copy()}
                 for i, name in enumerate((group + '-reset', group, group + '-snapshot', group + '-strict'))]
        reset = run / ('prefix-reset-headroom-' + group); reset.mkdir()
        save(reset / 'summary.json', {'pass': True, 'reset_confirmed': True, 'run_id': run.name, 'label': 'headroom-' + group,
             'helper_sha256': reader.CACHE_SHA, 'driver_sha256': reader.RESET_SHA})
        save(reset / 'reset-response.json', {'status': 200, 'body': '{"success":true}'})
        def metrics(value):
            return '\n'.join([name + ' 0' for name in cache.ACTIVITY['vllm']] + [name + ' ' + str(value) for name in cache.COUNTERS['vllm']]) + '\n'
        for name in ('before-idle', 'before-reset', 'after-reset'):
            (reset / (name + '.prom')).write_text(metrics(100))
        after = run / ('evidence-after-headroom-' + group); after.mkdir()
        (after / 'metrics.txt').write_text(metrics(200))
        (after / 'server.log').write_text('Synthetic test fixture only\n')
        save(after / 'snapshot.json', {'run_id': run.name, 'state': state,
             'files': {name: {'sha256': reader.sha(after / name)} for name in ('metrics.txt', 'server.log')},
             'processes': [{'pid': 11, 'start_clock_ticks': 100}, {'pid': 12, 'start_clock_ticks': 101}]})
        return run, group, {'controller': {'steps': steps}, 'reset_driver_sha256': reader.RESET_SHA}

    def test_raw_reset_and_monotonic_counter_gate(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            run, group, bound = self.fixture(Path(temporary))
            result = reader.controls(run, group, bound, self.modules['cache'])
            self.assertTrue(result['pass'])
            path = run / ('prefix-reset-headroom-' + group) / 'after-reset.prom'
            path.write_text(path.read_text().replace(' 100', ' 99'))
            with self.assertRaisesRegex(ValueError, 'Reset counter continuity'):
                reader.controls(run, group, bound, self.modules['cache'])

    def test_missing_counters_and_pid_change_fail_closed(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            run, group, bound = self.fixture(Path(temporary))
            bound['controller']['steps'][1]['state_after']['server_pid'] = 99
            with self.assertRaisesRegex(ValueError, 'PID continuity'):
                reader.controls(run, group, bound, self.modules['cache'])
            bound['controller']['steps'][1]['state_after']['server_pid'] = 12
            path = run / ('prefix-reset-headroom-' + group) / 'before-idle.prom'
            path.write_text('\n'.join(line for line in path.read_text().splitlines() if 'prefix_cache' not in line))
            with self.assertRaises(RuntimeError):
                reader.controls(run, group, bound, self.modules['cache'])

    def test_saved_semantic_failure_is_preserved_separate_from_cache_control(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            run, group, bound = self.fixture(Path(temporary))
            bound['controller']['steps'][1]['returncode'] = 1
            bound['controller']['steps'][3]['returncode'] = 1
            result = reader.controls(run, group, bound, self.modules['cache'])
            self.assertTrue(result['pass'])
            self.assertEqual(result['benchmark_returncode'], 1)

    def test_legacy_reset_must_match_explicit_manifest_binding(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            run, group, bound = self.fixture(Path(temporary))
            legacy = next(digest for digest in reader.RESET_PROOFS if digest != reader.RESET_SHA)
            path = run / ('prefix-reset-headroom-' + group) / 'summary.json'
            value = reader.read(path); value['driver_sha256'] = legacy; save(path, value)
            with self.assertRaisesRegex(ValueError, 'confirmation differs'):
                reader.controls(run, group, bound, self.modules['cache'])
            bound['reset_driver_sha256'] = legacy
            self.assertTrue(reader.controls(run, group, bound, self.modules['cache'])['pass'])

    def test_existing_archived_stream_and_comparator_integration(self):
        stage = reader.ROOT / 'results/candidate-vllm-draft-fp8-matrix-016/matrix003-coding-short-c1'
        self.assertTrue(stage.is_dir(), 'Archived integration fixture required')
        paired = self.modules['comparator'].compare(stage, stage)
        self.assertTrue(paired['all_pairs_qualified'])
        self.assertEqual(paired['pairs'][0]['qualified_aggregate_phase_ratio_b_over_a'], 1.0)
        self.assertTrue(self.modules['binder'].find_strict(stage)['pass'])
        group = paired['pairs'][0]['id']; directory = stage / group / 'request_0'
        response = reader.read(directory / 'response.json'); payload = reader.read(directory / 'request.json')
        measured = self.modules['strict'].analyze_stream(directory / 'stream.jsonl', response['metrics']['completion_tokens'], 512, payload['max_tokens'])
        self.assertTrue(measured['final_usage_reconciled'])
        self.assertEqual(measured['counter_errors'], [])


if __name__ == '__main__':
    unittest.main()
