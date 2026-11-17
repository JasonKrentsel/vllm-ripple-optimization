import json
from pathlib import Path
import tempfile
import unittest

from analyze_first import classify, inspect_failures


class ReportTests(unittest.TestCase):
    def test_caps_remain_separate_from_natural_failures(self):
        rows = [{'group': 'capped', 'qualified': False, 'requests': [{'truncated': True, 'finish_reason': 'length', 'quality': {'pass': False}}]},
                {'group': 'wrong', 'qualified': False, 'requests': [{'truncated': False, 'finish_reason': 'stop', 'quality': {'pass': False}}]}]
        value = classify(rows)
        self.assertEqual(value['eligible_groups'], 0)
        self.assertEqual(value['cap_containing_groups'], ['capped'])
        self.assertEqual(value['natural_quality_failure_groups'], ['wrong'])

    def test_isinstance_rejection_is_unresolved_without_granting_pass(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            group = 'meaningful-coding-4k-c1'; path = Path(directory) / group / 'request_0'; path.mkdir(parents=True)
            (path / 'response.json').write_text(json.dumps({'message': {'content': 'def invoice(lines, region, member):\n    return isinstance(region, str)\n'}}))
            request = {'finish_reason': 'stop', 'quality': {'pass': False, 'oracle': {'tests': {'error': 'ValueError: Calls must target safe builtins or declared exercise functions'}}}}
            row = {'directory': directory, 'group': group, 'requests': [request]}
            inspect_failures(row)
            self.assertEqual(request['failure_inspection']['classification'], 'isinstance_evaluator_coverage_unresolved')
            self.assertFalse(request['quality']['pass'])

    def test_capped_reasoning_not_marked_as_wrong_program(self):
        request = {'finish_reason': 'length', 'quality': {'pass': False}}
        inspect_failures({'group': 'meaningful-coding-4k-c1', 'requests': [request]})
        self.assertEqual(request['failure_inspection']['classification'], 'truncation_inconclusive')


if __name__ == '__main__':
    unittest.main()
