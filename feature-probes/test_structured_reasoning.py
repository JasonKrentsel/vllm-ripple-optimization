"""CPU-only checks of payloads, local continuation counting, and feature grading."""
from collections import UserDict
import json
import unittest

from probe_structured_reasoning import assess, build_case, count_case, final_matches, short_task


class FeatureTests(unittest.TestCase):
    def response(self, reasoning="317 times 23 is 7291; 89 times 7 is 623.", finish="stop"):
        return {"message": {"content": '{"answer":6668}', "reasoning_content": reasoning},
                "metrics": {"error": None, "saw_done": True, "finish_reason": finish,
                            "first_reasoning_delta_s": 0.1 if reasoning else None,
                            "usage": {"prompt_tokens": 100, "completion_tokens": 40, "completion_tokens_details": {"reasoning_tokens": 30 if reasoning else 0}},
                            "speculative_decoding": {"num_spec_steps": 8, "num_draft_tokens": None, "num_draft_tokens_nominal": 56, "num_accepted_draft_tokens": 25}}}

    def case(self, mode="thinking"):
        case = build_case(short_task(), mode, "sglang")
        case["local_prompt_tokens"] = 100
        return case

    def test_exact_sglang_payload_and_answer_not_leaked(self):
        task = short_task()
        direct, thinking = build_case(task, "direct", "sglang"), build_case(task, "thinking", "sglang")
        self.assertEqual(task["expected"], {"answer": 6668})
        self.assertEqual(thinking["messages"][:-1], direct["messages"])
        self.assertEqual(thinking["messages"][-1], {"role": "assistant", "content": "<think>\n"})
        self.assertIs(thinking["extra"]["continue_final_message"], True)
        self.assertEqual(thinking["extra"]["chat_template_kwargs"], {"thinking": True, "clear_thinking": False})
        self.assertIs(thinking["extra"]["separate_reasoning"], True)
        self.assertIs(thinking["extra"]["stream_reasoning"], True)
        self.assertNotIn("6668", json.dumps(thinking["messages"]))
        self.assertNotIn("enum", json.dumps(thinking["extra"]["response_format"]))
        self.assertNotIn("const", json.dumps(thinking["extra"]["response_format"]))

    def test_thinking_requires_generated_streamed_reasoning(self):
        self.assertTrue(assess(self.case(), self.response())["pass"])
        self.assertFalse(assess(self.case(), self.response(reasoning=""))["pass"])
        self.assertTrue(assess(self.case("direct"), self.response(reasoning=""))["pass"])

    def test_truncation_missing_metrics_and_bad_final_do_not_pass(self):
        self.assertEqual(assess(self.case(), self.response(finish="length"))["status"], "inconclusive")
        response = self.response()
        response["metrics"]["speculative_decoding"] = None
        self.assertEqual(assess(self.case(), response)["status"], "inconclusive")
        response = self.response()
        response["message"]["content"] = '{"answer":6667}'
        self.assertEqual(assess(self.case(), response)["status"], "fail")

    def test_exact_integer_no_duplicates_or_extra_fields(self):
        expected = {"answer": 6668}
        for value in ['{"answer":6668,"answer":6668}', '{"answer":"6668"}', '{"answer":6668,"extra":0}', '```json\n{"answer":6668}\n```']:
            self.assertFalse(final_matches(value, expected))
        self.assertFalse(final_matches('{"answer":true}', {"answer": 1}))

    def test_continuation_count_uses_correct_template_options(self):
        class Tokenizer:
            def __init__(self):
                self.options = []
            def apply_chat_template(self, messages, **kwargs):
                self.options.append(kwargs)
                count = 12 if kwargs["continue_final_message"] else 8
                return UserDict({"input_ids": list(range(count)), "attention_mask": [1] * count})
        tokenizer = Tokenizer()
        self.assertEqual(count_case(tokenizer, self.case("direct")), 8)
        self.assertEqual(count_case(tokenizer, self.case("thinking")), 12)
        self.assertIs(tokenizer.options[0]["add_generation_prompt"], True)
        self.assertIs(tokenizer.options[1]["add_generation_prompt"], False)
        self.assertIs(tokenizer.options[1]["thinking"], True)
        self.assertIs(tokenizer.options[1]["clear_thinking"], False)

    def test_long_fixture_is_reused_without_changing_archive_or_schema(self):
        task = {"id": "tuning_checksum", "messages": [{"role": "user", "content": "original archive"}],
                "schema": {"type": "object"}, "expected": {"early": 12, "middle": 13, "late": 14, "checksum": 76},
                "max_tokens": 8192, "context_tokens": 131072}
        case = build_case(task, "thinking", "sglang")
        self.assertEqual(case["messages"][0], task["messages"][0])
        self.assertEqual(case["extra"]["response_format"]["json_schema"]["schema"], task["schema"])
        self.assertEqual(case["max_tokens"], 8192)
        self.assertEqual(len(task["messages"]), 1)


if __name__ == "__main__":
    unittest.main()
