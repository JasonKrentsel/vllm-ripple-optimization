"""CPU-only fixture/scoring tests; no model or endpoint is contacted."""
from collections import UserDict
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bench-v2"))
from quality_fixtures import DEFINITIONS, KEYS, make_fixture
from probe import assess, strict_answer


class CharacterTokenizer:
    def __init__(self):
        self.kwargs = []

    def encode(self, text, **kwargs):
        return [ord(c) for c in text]

    def apply_chat_template(self, messages, **kwargs):
        self.kwargs.append(kwargs)
        ids = self.encode("USER:" + messages[0]["content"] + "ASSISTANT:")
        return UserDict({"input_ids": ids, "attention_mask": [1] * len(ids)})


class ProbeTests(unittest.TestCase):
    def fixture(self, index=0):
        return make_fixture(CharacterTokenizer(), DEFINITIONS[index], context_tokens=8192, max_tokens=2048, margin_tokens=128)

    def response(self, fixture, content=None, finish="stop"):
        return {"message": {"content": json.dumps(fixture["expected"]) if content is None else content},
                "metrics": {"error": None, "saw_done": True, "finish_reason": finish,
                            "usage": {"prompt_tokens": fixture["local_prompt_tokens"], "completion_tokens": 40,
                                      "completion_tokens_details": {"reasoning_tokens": 20}},
                            "speculative_decoding": {"num_spec_steps": 8, "num_draft_tokens": 56, "num_accepted_draft_tokens": 28}}}

    def test_line_boundary_markers_budget_and_explicit_thinking_flag(self):
        tokenizer = CharacterTokenizer()
        result = make_fixture(tokenizer, DEFINITIONS[0], 8192, 2048, 128)
        self.assertLessEqual(result["local_prompt_tokens"] + result["max_tokens"], result["context_tokens"])
        self.assertLessEqual(result["prompt_target_tokens"] - result["local_prompt_tokens"], 256)
        content = result["messages"][0]["content"]
        lines = content.splitlines()
        actual_markers = [line for line in lines if line.startswith("ANSWER_RECORD|")]
        self.assertEqual(len(actual_markers), 3)
        for key in KEYS:
            self.assertEqual(sum(line.startswith("ANSWER_RECORD|" + key + "|") for line in lines), 1)
        self.assertTrue(all(options["clear_thinking"] is False for options in tokenizer.kwargs))

    def test_fixed_seeds_independence_and_answer_free_schema(self):
        first, again, second = self.fixture(), self.fixture(), self.fixture(2)
        self.assertEqual(first, again)
        self.assertNotEqual(first["prompt_sha256"], second["prompt_sha256"])
        self.assertNotEqual(first["expected"], second["expected"])
        self.assertNotIn("enum", json.dumps(first["schema"]))
        self.assertNotIn("const", json.dumps(first["schema"]))
        for value in first["expected"].values():
            self.assertNotIn(value, json.dumps(first["schema"]))

    def test_checksum_and_exact_final_scoring(self):
        fixture = self.fixture(1)
        expected = fixture["expected"]
        self.assertEqual(expected["checksum"], 3 * expected["early"] + 2 * expected["middle"] + expected["late"])
        self.assertEqual(assess(fixture, self.response(fixture))["status"], "pass")
        wrong = dict(expected, checksum=expected["checksum"] + 1)
        self.assertEqual(assess(fixture, self.response(fixture, json.dumps(wrong)))["status"], "fail")

    def test_truncation_is_inconclusive_even_if_partial_final_matches(self):
        fixture = self.fixture()
        result = assess(fixture, self.response(fixture, finish="length"))
        self.assertEqual(result["status"], "inconclusive")
        self.assertTrue(result["strict_final_answer_matches"])
        response = self.response(fixture, content="", finish="length")
        response["message"]["reasoning_content"] = json.dumps(fixture["expected"])
        self.assertEqual(assess(fixture, response)["status"], "inconclusive")
        self.assertFalse(assess(fixture, response)["strict_final_answer_matches"])

    def test_rejects_duplicate_keys_extra_fields_wrong_types_and_fences(self):
        expected = {"x": 1}
        for text in ['{"x":1,"x":1}', '{"x":true}', '{"x":"1"}', '{"x":1,"extra":2}', '```json\n{"x":1}\n```', 'Here: {"x":1}']:
            with self.subTest(text=text):
                self.assertFalse(strict_answer(text, expected))
        self.assertTrue(strict_answer(' {"x":1}\n', expected))

    def test_missing_usage_or_speculation_is_not_a_full_pass(self):
        fixture = self.fixture()
        response = self.response(fixture)
        response["metrics"]["usage"] = None
        self.assertEqual(assess(fixture, response)["status"], "inconclusive")
        response = self.response(fixture)
        response["metrics"]["speculative_decoding"] = None
        self.assertEqual(assess(fixture, response)["status"], "inconclusive")
        self.assertEqual(assess(fixture, response, require_active_speculation=False)["status"], "pass")

    def test_sglang_activity_uses_nominal_proposals_without_claiming_actual_counts(self):
        fixture = self.fixture()
        response = self.response(fixture)
        response["metrics"]["speculative_decoding"] = {"num_spec_steps": 4, "num_draft_tokens": None,
                                                       "num_verified_draft_tokens": None, "num_draft_tokens_nominal": 16,
                                                       "num_accepted_draft_tokens": 4}
        result = assess(fixture, response)
        self.assertEqual(result["status"], "pass")
        self.assertTrue(result["speculation_active"])
        self.assertIsNone(result["speculative_decoding"]["num_draft_tokens"])


if __name__ == "__main__":
    unittest.main()
