"""Local CPU-only tests of burst/phase accounting and actual correctness checks."""
from collections import UserDict
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bench-v2"))
from stream_speed import aggregate, analyze_events
from run_speed import check_answer
from workloads import add_context, builtin_code, builtin_general


def event(t, count, reasoning=None, content=None, role=None):
    delta = {}
    if reasoning is not None:
        delta["reasoning"] = reasoning
    if content is not None:
        delta["content"] = content
    if role is not None:
        delta["role"] = role
    return {"elapsed_s": t, "event": {"choices": [{"index": 0, "delta": delta}], "usage": {"completion_tokens": count}}}


class CharacterTokenizer:
    def apply_chat_template(self, messages, **kwargs):
        text = "".join(message["content"] for message in messages) + "ASSISTANT:"
        return UserDict({"input_ids": [ord(c) for c in text], "attention_mask": [1] * len(text)})


class SpeedTests(unittest.TestCase):
    def tempdir(self):
        root = HERE / "test-temp"
        root.mkdir(exist_ok=True)
        result = tempfile.TemporaryDirectory(dir=root)
        self.assertEqual(Path(result.name).resolve().parent, root)
        return result

    def test_first_burst_not_assumed_one_token(self):
        records = [event(1, 0, content="", role="assistant"), event(10, 8, content="abcdefgh"),
                   event(11, 16, content="ijklmnop"), event(12, 24, content="qrstuvwx")]
        speed = analyze_events(records, 24, 8)["post_first_burst"]
        self.assertEqual(speed["observed_tokens"], 16)
        self.assertEqual(speed["tokens_per_second"], 8)
        self.assertEqual(speed["fixed_window_actual_tokens"], 8)

    def test_reasoning_interior_excludes_prefill_final_and_shared_boundary(self):
        records = [event(10, 5, reasoning="opening"), event(11, 10, reasoning="inside1"),
                   event(12, 15, reasoning="inside2"), event(13, 20, reasoning="inside3"),
                   event(14, 25, reasoning="last pure"), event(15, 30, reasoning="boundary"),
                   event(15.001, 30, content="final starts"), event(20, 50, content="final ends")]
        speed = analyze_events(records, 50, 5)
        inner = speed["reasoning_inner"]
        self.assertEqual(inner["first_count"], 10)
        self.assertEqual(inner["last_count"], 20)
        self.assertEqual(inner["duration_s"], 2)
        self.assertEqual(inner["tokens_per_second"], 5)
        self.assertEqual(speed["positive_counter_points"], 7)

    def test_missing_or_nonmonotone_counts_never_fabricate_rate(self):
        self.assertFalse(analyze_events([event(2, 10, content="one burst")], 10)["post_first_burst"]["available"])
        result = analyze_events([event(1, 10, content="a"), event(2, 9, content="b"), event(3, 12, content="c")], 12)
        self.assertTrue(result["counter_errors"])
        self.assertFalse(result["post_first_burst"]["available"])

    def test_phase_aggregate_uses_interval_union_and_reports_overlap(self):
        results = [{"metrics": {"wall_started_unix": 100}, "speed": {"reasoning_inner": {"available": True, "observed_tokens": 10, "start_s": 1, "end_s": 3}}},
                   {"metrics": {"wall_started_unix": 100}, "speed": {"reasoning_inner": {"available": True, "observed_tokens": 20, "start_s": 2, "end_s": 4}}}]
        result = aggregate(results, "reasoning_inner")
        self.assertEqual(result["union_duration_s"], 3)
        self.assertEqual(result["aggregate_active_interval_tps"], 10)
        self.assertEqual(result["all_request_phase_overlap_s"], 1)

    def test_context_padding_has_exact_budget_and_independent_prefixes(self):
        tokenizer = CharacterTokenizer()
        first, count = add_context(tokenizer, [{"role": "user", "content": "A fixed task."}], "8k", 4096, 123)
        second, other = add_context(tokenizer, [{"role": "user", "content": "A fixed task."}], "8k", 4096, 456)
        self.assertGreaterEqual(count, 8192 - 256)
        self.assertLessEqual(count, 8192)
        self.assertLessEqual(other, 8192)
        self.assertNotEqual(first, second)

    def test_general_correctness_and_forced_length_classification(self):
        task = builtin_general(42)
        response = {"message": {"content": task["expected"]}, "metrics": {"error": None, "saw_done": True, "finish_reason": "stop"}}
        with self.tempdir() as temp:
            self.assertTrue(check_answer(task, response, Path(temp), "", False)["pass"])
            self.assertFalse(check_answer(task, response, Path(temp), "", True)["pass"])
            response["metrics"]["finish_reason"] = "length"
            self.assertEqual(check_answer(task, response, Path(temp), "", False)["status"], "inconclusive")

    def test_combined_code_fixture_reference_executes_all_tests(self):
        task = builtin_code(HERE.parent / "bench-expanded/tasks.json")
        references = json.loads((HERE.parent / "bench-expanded/reference-solutions.json").read_text())
        source = "\n".join(references[case["id"]] for case in task["test_tasks"])
        response = {"message": {"content": source}, "metrics": {"error": None, "saw_done": True, "finish_reason": "stop"}}
        with self.tempdir() as temp:
            result = check_answer(task, response, Path(temp), "", False)
        self.assertTrue(result["pass"])
        self.assertEqual(len(result["tests"]), 4)

    def test_real_reasoning_oracle_cli_integration(self):
        task = json.loads((HERE.parent / "reasoning-cases/tasks.json").read_text())["tasks"][0]
        task = {**task, "checker": "external"}
        response = {"message": {"content": '{"total_tilings":661,"exactly_8_vertical":223}'},
                    "metrics": {"error": None, "saw_done": True, "finish_reason": "stop"}}
        with self.tempdir() as temp:
            result = check_answer(task, response, Path(temp), HERE.parent / "reasoning-cases/oracle.py", False)
        self.assertTrue(result["pass"])


if __name__ == "__main__":
    unittest.main()
