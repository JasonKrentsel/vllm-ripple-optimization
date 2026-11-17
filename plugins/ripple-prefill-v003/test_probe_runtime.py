"""CPU-only negative controls for the feature gate; no model imports or network."""
import copy
import hashlib
from pathlib import Path
import unittest

from probe_runtime import PLUGIN_SHA256, assess, build_case, strict_object


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.task = {"id": "fixture", "messages": [{"role": "user", "content": "Compute."}],
                     "schema": {"type": "object", "properties": {"answer": {"type": "integer"}},
                                "required": ["answer"], "additionalProperties": False},
                     "expected": {"answer": 6668}, "max_tokens": 8192, "context_tokens": 131072}
        self.case = build_case(self.task, True, "vllm")
        self.case["local_prompt_tokens"] = 100
        self.response = {"message": {"content": '{"answer":6668}', "reasoning_content": "Work."},
            "metrics": {"engine": "vllm", "usage": {"prompt_tokens": 100, "completion_tokens": 600},
                "error": None, "saw_done": True, "finish_reason": "stop",
                "first_reasoning_delta_s": 0.5, "retokenized_reasoning_tokens": 550,
                "speculative_decoding": {"num_spec_steps": 100, "num_draft_tokens": 700,
                    "num_verified_draft_tokens": 650, "num_accepted_draft_tokens": 450}}}

    def judge(self, minimum=512):
        return assess(self.case, self.task, self.response, None, minimum)

    def test_plugin_is_exact_v002(self):
        self.assertEqual(hashlib.sha256(Path(__file__).with_name("ripple_prefill_reasoning.py").read_bytes()).hexdigest(), PLUGIN_SHA256)

    def test_same_prompt_between_modes_and_no_oracle_in_schema(self):
        other = build_case(self.task, False, "vllm")
        self.assertEqual(other["messages"], self.case["messages"])
        self.assertNotIn("response_format", other["extra"])
        self.assertEqual(len(self.task["messages"]), 1)
        self.assertNotIn("const", str(self.case["extra"]["response_format"]))
        self.assertNotIn("6668", str(self.case["extra"]["response_format"]))

    def test_positive_and_bad_final(self):
        self.assertTrue(self.judge()["pass"])
        self.response["message"]["content"] = '{"answer":6669}'
        self.assertFalse(self.judge()["pass"])

    def test_reject_false_evidence(self):
        for bad in ['{"answer":6668,"answer":6668}', '```json\n{"answer":6668}\n```',
                    '{"answer":true}', '{"answer":6668,"extra":1}', '{"answer":NaN}']:
            self.response["message"]["content"] = bad
            self.assertFalse(self.judge()["pass"], bad)

    def test_reasoning_must_stream_and_be_long(self):
        self.response["metrics"]["retokenized_reasoning_tokens"] = 10
        result = self.judge()
        self.assertTrue(result["feature_pass"])
        self.assertEqual(result["status"], "inconclusive_long_reasoning")
        self.response["metrics"]["first_reasoning_delta_s"] = None
        self.assertFalse(self.judge()["feature_pass"])

    def test_no_fake_speculation_or_phase_claim(self):
        self.response["metrics"]["speculative_decoding"]["num_verified_draft_tokens"] = 0
        self.assertFalse(self.judge()["pass"])
        self.response["metrics"]["speculative_decoding"] = None
        self.assertEqual(self.judge()["status"], "inconclusive_evidence")

    def test_cap_and_prompt_mismatch(self):
        self.response["metrics"]["finish_reason"] = "length"
        self.assertEqual(self.judge()["status"], "inconclusive_output_cap")
        self.response["metrics"]["finish_reason"] = "stop"
        self.response["metrics"]["usage"]["prompt_tokens"] += 1
        self.assertFalse(self.judge()["pass"])


if __name__ == "__main__":
    unittest.main()
