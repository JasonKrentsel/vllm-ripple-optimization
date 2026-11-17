import copy
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import revalidate


class Binder:
    @staticmethod
    def finite(value, positive=False):
        return type(value) in (int, float) and math.isfinite(value) and (not positive or value > 0)

    @staticmethod
    def valid_phase(request):
        return request.get('valid_phase') is True


def fixture(recovery=True, concurrency=1):
    request = {'artifact_issues': [], 'finish_reason': 'stop', 'forced_length': False,
               'context_count_pass': True, 'controller_time_scope_pass': True,
               'strict_final_reconciled': True, 'strict_counter_errors': [],
               'valid_phase': True, 'primary_first512': {'available': True}}
    lane = {'strict_accounting_eligible': not recovery, 'errors': [],
            'final_usage_reconciled': True, 'phase': 'post_first_burst',
            'measured_phase': {'available': True, 'fixed_window_complete': True,
                               'tokens_per_second': 123.0}}
    record = {'status': 'evaluated_natural', 'old_pass_reproduced': True,
              'old_oracle': {'pass': not recovery, 'tests': {'error': 'ValueError: Calls must target safe builtins or declared exercise functions'}},
              'new_oracle': {'pass': True, 'integer_output_contract_pass': True,
                             'tests': {'cases': [{'pass': True}] * 96}},
              'transport_complete': True, 'source_identity_pass': True}
    stage = {'group': 'meaningful-coding-4k-c' + str(concurrency), 'qualified': not recovery,
             'errors': [], 'memory': {'pass': True},
             'telemetry': {'no_observed_preemptions_or_retractions': True},
             'cache': {'pass': True, 'benchmark_returncode': int(recovery), 'strict_returncode': int(recovery)},
             'strict': {'errors': list(revalidate.SEMANTIC_STRICT_ERRORS) if recovery else [],
                        'groups': [{'id': 'meaningful-coding-4k-c' + str(concurrency),
                                    'strict_speed_ranking_eligible': not recovery,
                                    'original_speed_ranking_eligible': not recovery,
                                    'requests': [copy.deepcopy(lane) for _ in range(concurrency)]}]},
             'requests': [copy.deepcopy(request) for _ in range(concurrency)],
             'aggregate': {'available': True, 'aggregate_active_interval_tps': 123.0,
                           'all_request_phase_overlap_s': 1.0 if concurrency == 2 else None}}
    return stage, [copy.deepcopy(record) for _ in range(concurrency)]


class RevalidationTests(unittest.TestCase):
    def test_equal_drifted_fixtures_refuse_before_oracle_import(self):
        lock = revalidate.read(revalidate.ROOT / 'context-matrix-v001/source-lock.json')['files']
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory); candidate = root / 'candidate'; original = root / 'context-matrix-v001'
            candidate.mkdir(); original.mkdir()
            data = (revalidate.HERE / 'context_fixtures.py').read_bytes()
            for path in (candidate, original):
                (path / 'context_fixtures.py').write_bytes(data)
            revalidate.verify_fixtures(lock, root, candidate)
            for path in (candidate, original):
                (path / 'context_fixtures.py').write_bytes(data + b'\n# equal drift\n')
            with self.assertRaisesRegex(ValueError, 'Original96-case fixture source changed'):
                revalidate.verify_fixtures(lock, root, candidate)

    def test_only_documented_recovery_and_unchanged_qualified_pass(self):
        for recovery in (True, False):
            stage, records = fixture(recovery)
            before = copy.deepcopy(stage)
            self.assertTrue(revalidate.supplement_gate(stage, records, Binder)['pass'])
            self.assertEqual(stage, before, 'Original flags must not be mutated')

    def test_unchanged_outcome_cannot_promote_unexplained_old_failure(self):
        stage, records = fixture(False)
        stage['qualified'] = False
        stage['cache']['benchmark_returncode'] = 1
        self.assertFalse(revalidate.supplement_gate(stage, records, Binder)['pass'])

    def test_recovery_never_excuses_nonsemantic_gate(self):
        changes = [lambda s, r: s['memory'].update({'pass': False}),
                   lambda s, r: s['cache'].update({'pass': False}),
                   lambda s, r: s['cache'].update({'benchmark_returncode': 2}),
                   lambda s, r: s['telemetry'].update({'no_observed_preemptions_or_retractions': None}),
                   lambda s, r: s['strict']['errors'].append('Strict report lacks required raw-source hashes'),
                   lambda s, r: s['strict']['groups'][0]['requests'][0].update({'final_usage_reconciled': False}),
                   lambda s, r: s['strict']['groups'][0]['requests'][0].update({'phase': 'reasoning_inner'}),
                   lambda s, r: s['strict']['groups'][0]['requests'].clear(),
                   lambda s, r: s['strict']['groups'][0].update({'original_speed_ranking_eligible': None}),
                   lambda s, r: s['requests'][0].update({'strict_counter_errors': ['nonmonotone']}),
                   lambda s, r: s['requests'][0].update({'context_count_pass': False}),
                   lambda s, r: s['requests'][0].update({'controller_time_scope_pass': False}),
                   lambda s, r: s['requests'][0].update({'valid_phase': False}),
                   lambda s, r: s['aggregate'].update({'aggregate_active_interval_tps': float('nan')}),
                   lambda s, r: r[0].update({'source_identity_pass': False}),
                   lambda s, r: r[0].update({'transport_complete': False})]
        for index, change in enumerate(changes):
            with self.subTest(index=index):
                stage, records = fixture()
                change(stage, records)
                self.assertFalse(revalidate.supplement_gate(stage, records, Binder)['pass'])

    def test_new_pass_requires_old_reproduction_and_exact_builtin_rejection(self):
        for field in ('old_pass_reproduced', 'exact_error', 'integer_contract', 'case_count'):
            stage, records = fixture()
            if field == 'old_pass_reproduced':
                records[0][field] = False
            elif field == 'exact_error':
                records[0]['old_oracle']['tests']['error'] = 'Unrelated crash'
            elif field == 'integer_contract':
                records[0]['new_oracle']['integer_output_contract_pass'] = False
            else:
                records[0]['new_oracle']['tests']['cases'].pop()
            self.assertFalse(revalidate.supplement_gate(stage, records, Binder)['pass'])

    def test_missing_capped_and_failed_lanes_never_qualify(self):
        for status in ('missing_response', 'missing_or_not_final_archive', 'capped_inconclusive', 'non_natural_inconclusive'):
            stage, records = fixture()
            records[0]['status'] = status
            self.assertFalse(revalidate.supplement_gate(stage, records, Binder)['pass'])
        stage, records = fixture()
        records[0]['new_oracle']['pass'] = False
        self.assertFalse(revalidate.supplement_gate(stage, records, Binder)['pass'])

    def test_c2_requires_each_lane_and_positive_overlap(self):
        stage, records = fixture(concurrency=2)
        self.assertTrue(revalidate.supplement_gate(stage, records, Binder)['pass'])
        stage['aggregate']['all_request_phase_overlap_s'] = 0
        self.assertFalse(revalidate.supplement_gate(stage, records, Binder)['pass'])
        stage['aggregate']['all_request_phase_overlap_s'] = 1
        records.pop()
        self.assertFalse(revalidate.supplement_gate(stage, records, Binder)['pass'])

    def test_untrusted_lock_refused_before_importing_oracles_or_writing_output(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            root = Path(directory)
            lock = root / 'source-lock.json'; lock.write_text('{}')
            command = [sys.executable, '-B', str(Path(revalidate.__file__))]
            for flag in (*revalidate.RUNS, 'original-prepared', 'headroom-prepared', 'cache-helper'):
                command += ['--' + flag, str(root / 'missing')]
            command += ['--source-lock', str(lock), '--output', str(root / 'output')]
            result = subprocess.run(command, capture_output=True, text=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Exact original source lock differs', result.stderr)
            self.assertFalse((root / 'output').exists())


if __name__ == '__main__':
    unittest.main()
