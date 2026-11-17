import copy
import importlib.util
import json
from pathlib import Path
import sys
import unittest

import heldout

ROOT = Path(__file__).resolve().parents[2] / "ripple-inference"
sys.path[:0] = [str(ROOT / "bench-v3-r2"), str(ROOT / "long-quality-v2")]
import quality_fixtures as builder


class CharacterTokenizer:
    def encode(self, text, **kwargs):
        return list(map(ord, text))

    def apply_chat_template(self, messages, **kwargs):
        return self.encode("TEMPLATE\n" + messages[0]["content"] + "\nASSISTANT")


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tokenizer = CharacterTokenizer()
        cls.fixtures = [builder.make_fixture(cls.tokenizer, d, heldout.CONTEXT, heldout.CAP, heldout.MARGIN)
                        for d in heldout.DEFINITIONS]

    def test_frozen_pair_budget_and_distributed_complete_markers(self):
        audit = heldout.validate_pair(self.tokenizer, self.fixtures, builder)
        self.assertTrue(audit["pass"])
        self.assertLess(audit["shared_prefix_tokens"], 256)
        self.assertNotEqual(self.fixtures[0]["expected"], self.fixtures[1]["expected"])
        for f in self.fixtures:
            self.assertLessEqual(f["local_prompt_tokens"] + heldout.CAP, heldout.CONTEXT)
            self.assertGreaterEqual(f["local_prompt_tokens"], heldout.TARGET - 256)
            content = f["messages"][0]["content"]
            lines = [x for x in content.splitlines() if x.startswith("ANSWER_RECORD|")]
            self.assertEqual(len(lines), 3)
            for marker, field in zip(lines, ["early", "middle", "late"]):
                self.assertEqual(int(marker.rsplit("|", 1)[1]), f["expected"][field])
            positions = [x["character_offset"] / len(content) for x in f["markers"]]
            self.assertLess(positions[0], .1)
            self.assertTrue(.45 < positions[1] < .55)
            self.assertGreater(positions[2], .9)
            self.assertNotIn('"const"', json.dumps(f["schema"]))
            self.assertNotIn('"enum"', json.dumps(f["schema"]))
            self.assertNotIn(json.dumps(f["expected"]), content)

    def test_oracle_rejects_prose_duplicate_extra_wrong_bool_float(self):
        expected = self.fixtures[0]["expected"]
        answer = json.dumps(expected)
        self.assertTrue(heldout.strict_answer(" \n" + answer + "\n", expected))
        bad = ["```json\n"+answer+"\n```", "Answer: "+answer, answer+" {}", answer[:-1]+',"early":1}',
               json.dumps({**expected, "extra": 0}), json.dumps({**expected, "early": True}),
               json.dumps({**expected, "early": float(expected["early"])}),
               json.dumps({**expected, "checksum": expected["checksum"]+1}),
               json.dumps({**expected, "checksum": float('nan')})]
        for content in bad:
            with self.subTest(content=content):
                self.assertFalse(heldout.strict_answer(content, expected))

    def response(self):
        f = self.fixtures[0]
        return {"message": {"content": json.dumps(f["expected"])}, "metrics": {
            "saw_done": True, "finish_reason": "stop", "error": None, "speculation_active": True,
            "usage": {"prompt_tokens": f["local_prompt_tokens"], "completion_tokens": 50,
                      "total_tokens": f["local_prompt_tokens"]+50}}}

    def test_natural_answer_pass_and_capped_answer_inconclusive(self):
        r = self.response()
        self.assertTrue(heldout.assess(self.fixtures[0], r)["pass"])
        r["metrics"]["finish_reason"] = "length"
        self.assertEqual(heldout.assess(self.fixtures[0], r)["status"], "inconclusive")

    def test_usage_missing_boolean_nonadditive_or_overflow_rejected(self):
        for key, value in [("prompt_tokens", True), ("completion_tokens", None),
                           ("completion_tokens", 4097), ("total_tokens", 10**100),
                           ("total_tokens", 1), ("prompt_tokens", heldout.TARGET+1)]:
            r = self.response(); r["metrics"]["usage"][key] = value
            self.assertEqual(heldout.assess(self.fixtures[0], r)["status"], "invalid")

    def test_modified_window_and_shared_pair_rejected(self):
        fixtures = copy.deepcopy(self.fixtures)
        fixtures[0]["max_tokens"] = 8192
        with self.assertRaises(ValueError):
            heldout.validate_pair(self.tokenizer, fixtures, builder)
        fixtures = copy.deepcopy(self.fixtures)
        fixtures[1]["messages"] = fixtures[0]["messages"]
        fixtures[1]["local_prompt_tokens"] = fixtures[0]["local_prompt_tokens"]
        with self.assertRaises(ValueError):
            heldout.validate_pair(self.tokenizer, fixtures, builder)

    def test_interruption_missing_reset_nan_positive_and_zero(self):
        key = 'vllm:num_preemptions_total{engine="0"}'
        for values, expected in [([0, 0], "pass"), ([0, 1], "fail"), ([1, 0], "counter_reset"),
                                 ([0, float('nan')], "invalid_values")]:
            result = heldout.interruption_gate([{"server": {key: v}} for v in values], "vllm")
            self.assertEqual(result["status"], expected)
        missing = heldout.interruption_gate([{"server": {}}, {"server": {}}], "sglang")
        self.assertEqual(missing["status"], "unverified_missing")
        self.assertIsNone(missing["zero_observed"])
        disappeared = heldout.interruption_gate([{"server": {key: 0}}, {"server": {}}], "vllm")
        self.assertEqual(disappeared["status"], "invalid_coverage")

    def test_overlap_report_does_not_invent_overlap(self):
        response = lambda start, first, last: {"metrics": {"wall_started_unix": start,
                                                        "first_output_delta_s": first,
                                                        "last_output_delta_s": last}}
        result = heldout.overlap_evidence([response(100, 1, 2), response(100, 3, 4)], [], "vllm")
        self.assertEqual(result["decode_intersection_s"], 0)
        self.assertFalse(result["observed_two_running"])


if __name__ == "__main__":
    unittest.main()
