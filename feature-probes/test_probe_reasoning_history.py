import unittest

from probe_reasoning_history import fixture, inspect_prompt, flatten_token_ids, redact


class ProbeClassificationTests(unittest.TestCase):
    def prompt(self, body):
        return '<|im_start|>assistant\n' + body + '<|im_end|>\n<|im_start|>user\nContinue<|im_end|>\n<|im_start|>assistant\n'

    def test_retention_and_negative_control(self):
        s = 'UNIQUE_SENTINEL'
        retained = self.prompt('<think>\n' + s + '\n</think>\nVisible prior answer.')
        removed = self.prompt('Visible prior answer.')
        self.assertTrue(inspect_prompt(retained, s, False, 'ordinary')['pass'])
        self.assertTrue(inspect_prompt(removed, s, True, 'ordinary')['pass'])
        self.assertFalse(inspect_prompt(removed, s, False, 'ordinary')['pass'])
        self.assertFalse(inspect_prompt(retained, s, True, 'ordinary')['pass'])

    def test_wrong_frame_duplicate_and_wrong_role_fail(self):
        s = 'UNIQUE_SENTINEL'
        for body in (s + 'Visible prior answer.', '<think>' + s + '</think>Visible prior answer.',
                     '<think>\n' + s + '\n</think>\n' + s + 'Visible prior answer.'):
            self.assertFalse(inspect_prompt(self.prompt(body), s, False, 'ordinary')['pass'])
        self.assertFalse(inspect_prompt(self.prompt('Visible prior answer.') + s, s, False, 'ordinary')['pass'])

    def test_tool_arguments_must_be_object(self):
        s = 'UNIQUE_SENTINEL'
        body = '<think>\n' + s + '\n</think>\n<tool_call>\n{"name":"probe_lookup","arguments":{"key":"example"}}\n</tool_call>'
        prompt = self.prompt(body).replace('Continue', '<tool_response>\n{"result":"found"}\n</tool_response>')
        self.assertTrue(inspect_prompt(prompt, s, False, 'tool')['pass'])
        self.assertFalse(inspect_prompt(prompt.replace('{"key":"example"}', '"wrong"'), s, False, 'tool')['pass'])

    def test_fixture_aliases_are_distinct(self):
        for alias, keys in [('compat_both', {'reasoning', 'reasoning_content'}),
                            ('reasoning_content_only', {'reasoning_content'}), ('reasoning_only', {'reasoning'})]:
            payload, sentinel = fixture('tool', 'model', alias, False)
            assistant = payload['messages'][2]
            self.assertEqual({k for k in assistant if k.startswith('reasoning')}, keys)
            self.assertTrue(all(assistant[k] == sentinel for k in keys))

    def test_response_count_validation_and_redaction(self):
        self.assertEqual(flatten_token_ids({'tokens': [[1, 2]], 'count': [2]}), [1, 2])
        with self.assertRaises(ValueError):
            flatten_token_ids({'tokens': [1, 2], 'count': 1})
        self.assertEqual(redact({'error': ['secret-value']}, 'secret-value'), {'error': ['[REDACTED]']})


if __name__ == '__main__':
    unittest.main()
