import copy
import unittest

import summarize


class SummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = summarize.read(summarize.HERE / 'original/report.json')
        cls.headroom = summarize.read(summarize.HERE / 'headroom/report.json')
        cls.supplement = summarize.read(summarize.ROOT / 'research/evaluator-isinstance-v001/results-002/revalidation.json')
        cls.evaluator = summarize.load('supplement')
        reader = summarize.load('original')
        cls.binder = reader.load(reader.ROOT / reader.PINS['binder'][0], 'test_b_pair_binder', reader.PINS['binder'][1])

    def fixture(self, group='meaningful-coding-114k-c1', condition='original'):
        report = self.report if condition == 'original' else self.headroom
        row = copy.deepcopy(next(g for g in report['groups'] if g['id'] == group))
        entries = {g['run']: copy.deepcopy(g) for g in self.supplement['groups'] if g['condition'] == condition and g['group'] == group}
        records = {key: [copy.deepcopy(s) for s in self.supplement['slots'] if s['run'] == key and s['condition'] == condition and s['group'] == group] for key in ('b005', 'b006')}
        return row, entries, records

    def gate(self, row, entries, records):
        return summarize.supplemented_pair(row, entries, records, self.evaluator, self.binder)

    def test_recovered_pair_is_separate_and_original_false_stays_false(self):
        row, entries, records = self.fixture()
        self.assertFalse(row['qualified'])
        result = self.gate(row, entries, records)
        self.assertTrue(result['eligible'])
        self.assertEqual(result['ratio_b_over_a'], row['comparison']['observed_aggregate_phase_ratio_b_over_a'])
        self.assertFalse(row['qualified'])

    def test_recovery_cannot_excuse_pair_input_or_evidence_mismatch(self):
        changes = [lambda r, e: r['global_comparison_issues'].append('changed source'),
                   lambda r, e: r['model_identity'].update({'passed': False}),
                   lambda r, e: r['identity'][0].update({'actual_request_bytes': False}),
                   lambda r, e: r['comparison']['requests'][0]['payload_difference_keys'].append('messages'),
                   lambda r, e: e['b005']['original_stage_evidence'].update({'unbound': True})]
        for index, change in enumerate(changes):
            with self.subTest(index=index):
                row, entries, records = self.fixture(); change(row, entries)
                self.assertFalse(self.gate(row, entries, records)['eligible'])

    def test_raw_nonsemantic_gate_is_recomputed_not_trusted_from_saved_true(self):
        row, entries, records = self.fixture()
        row['a']['requests'][0]['strict_counter_errors'] = ['bad counter']
        entries['b005']['original_stage_evidence'] = copy.deepcopy(row['a'])
        self.assertTrue(entries['b005']['supplemental_semantic_qualification']['pass'])
        self.assertFalse(self.gate(row, entries, records)['eligible'])

    def test_caps_and_real_failures_stay_unqualified(self):
        for group, condition in [('meaningful-coding-4k-c1', 'original'), ('meaningful-coding-64k-c2', 'headroom'), ('meaningful-general-32k-c2', 'original')]:
            row, entries, records = self.fixture(group, condition)
            self.assertFalse(self.gate(row, entries, records)['eligible'])


if __name__ == '__main__':
    unittest.main()
