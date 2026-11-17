import copy
import unittest

import context_view as view


class OutputViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        reader = view.load('original')
        cls.binder = reader.load(reader.ROOT / reader.PINS['binder'][0], 'all_output_test_binder', reader.PINS['binder'][1])
        cls.report = view.read(view.ROOT / 'research/context-pair-a026-a027-v001/original/report.json')

    def stage(self, group, side='a'):
        return copy.deepcopy(next(row for row in self.report['groups'] if row['id'] == group)[side])

    def gate(self, stage, transport=None):
        return view.output_gate(stage, transport if transport is not None else [True] * len(stage['requests']), self.binder)

    def test_valid_cap_and_wrong_answer_are_output_measurements_only(self):
        capped = self.stage('meaningful-coding-4k-c1')
        wrong = self.stage('meaningful-coding-114k-c1')
        self.assertFalse(capped['qualified']); self.assertFalse(wrong['qualified'])
        cap = self.gate(capped); answer = self.gate(wrong)
        self.assertTrue(cap['eligible']); self.assertEqual(cap['capped_lanes'], [0]); self.assertFalse(cap['all_natural_stop'])
        self.assertTrue(answer['eligible']); self.assertEqual(answer['capped_lanes'], []); self.assertTrue(answer['all_natural_stop'])
        self.assertFalse(answer['original_answer_grades'][0]['pass'])

    def test_answer_annotation_never_excuses_nonsemantic_failure(self):
        changes = [lambda s: s['memory'].update({'pass': False}),
                   lambda s: s['cache'].update({'pass': False}),
                   lambda s: s['cache'].update({'benchmark_returncode': 2}),
                   lambda s: s['telemetry'].update({'no_observed_preemptions_or_retractions': None}),
                   lambda s: s['strict']['errors'].append('Strict report lacks required raw-source hashes'),
                   lambda s: s['requests'][0].update({'strict_final_reconciled': False}),
                   lambda s: s['requests'][0].update({'strict_counter_errors': ['nonmonotone']}),
                   lambda s: s['requests'][0].update({'context_count_pass': False}),
                   lambda s: s['requests'][0].update({'controller_time_scope_pass': False}),
                   lambda s: s['requests'][0].update({'forced_length': True}),
                   lambda s: s['strict']['groups'][0]['requests'][0].update({'phase': 'wrong'}),
                   lambda s: s['strict']['groups'][0]['requests'].clear()]
        for index, change in enumerate(changes):
            with self.subTest(index=index):
                stage = self.stage('meaningful-coding-4k-c1'); change(stage)
                self.assertFalse(self.gate(stage)['eligible'])
        self.assertFalse(self.gate(self.stage('meaningful-coding-4k-c1'), [False])['eligible'])

    def test_missing_phase_coverage_and_no_c2_overlap_still_refuse(self):
        stage = self.stage('meaningful-general-4k-c2')
        stage['aggregate']['all_request_phase_overlap_s'] = 0
        self.assertFalse(self.gate(stage)['eligible'])
        stage = self.stage('meaningful-coding-4k-c1')
        stage['requests'][0]['primary_first512']['available'] = False
        self.assertFalse(self.gate(stage)['eligible'])
        stage['requests'][0]['primary_full']['available'] = False
        self.assertFalse(self.gate(stage)['eligible'])


if __name__ == '__main__':
    unittest.main()
