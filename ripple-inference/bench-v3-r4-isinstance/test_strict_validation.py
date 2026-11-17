"""Independent-review regression cases plus path-independent identity checks."""
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agentic_speed import summarize_tasks
from compare_runs import REQUIRED_CODE, compare
from ripple_bench import Client, text_task
from stream_speed import analyze_events
from test_agentic_speed import event, metric, task


HERE = Path(__file__).resolve().parent


def wire(events):
    return io.BytesIO(("".join("data: " + json.dumps(event) + "\n\n" for event in events) + "data: [DONE]\n\n").encode())


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


class StrictValidationTests(unittest.TestCase):
    def setUp(self):
        root = HERE / "test-temp"
        root.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=root)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_missing_final_count_retains_quality_but_never_qualifies_speed(self):
        events = [event(index, count, reasoning="step")["event"] for index, count in enumerate((1, 700, 1400, 2100, 2800), 1)]
        events += [event(6, 2801, content="OK")["event"],
                   {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 42}}]
        with patch("urllib.request.urlopen", side_effect=lambda *args, **kwargs: wire(events)):
            result = text_task(Client("http://127.0.0.1:1", "mock"),
                               {"id": "missing-final", "category": "reasoning", "split": "tuning", "prompt": "test", "expected": "OK", "max_tokens": 4096}, self.root / "missing")
        self.assertTrue(result["pass"], "Content-quality gate is preserved")
        self.assertIsNone(result["turn_metrics"][0]["completion_tokens"])
        self.assertTrue(result["turn_metrics"][0]["cumulative_output_speed"]["counter_errors"])
        self.assertFalse(summarize_tasks([result], memory_gate=True)["primary_speed_ranking_eligible"])

    def test_malformed_usage_counts_never_abort_or_invent_rates(self):
        for index, value in enumerate((10**400, -1, True, "20", 2.5, None, float("nan"))):
            events = [{"choices": [{"index": 0, "delta": {"content": "OK"}, "finish_reason": "stop"}], "usage": {"completion_tokens": value}}]
            directory = self.root / str(index)
            with patch("urllib.request.urlopen", side_effect=lambda *args, **kwargs: wire(events)):
                response = Client("http://127.0.0.1:1", "mock").chat([], directory, max_tokens=4096)
            self.assertTrue((directory / "response.json").is_file())
            self.assertTrue((directory / "stream.jsonl").is_file())
            self.assertIsNone(response["metrics"]["completion_tokens"])
            self.assertIsNone(response["metrics"]["completion_tokens_per_response_second"])
            self.assertFalse(response["metrics"]["cumulative_output_speed"]["post_first_burst"]["available"])
        events[0]["usage"] = [1, 2]
        with patch("urllib.request.urlopen", side_effect=lambda *args, **kwargs: wire(events)):
            response = Client("http://127.0.0.1:1", "mock").chat([], self.root / "list")
        self.assertIsNone(response["metrics"]["usage"])
        self.assertEqual(response["metrics"]["usage_raw"], [1, 2])

    def test_nonfinite_negative_and_reversed_time_are_ineligible(self):
        for bad in (float("nan"), float("inf"), -1, 2, 10**400):
            records = [event(1, 1, content="a"), event(2, 700, content="b"), event(3, 1400, content="c"), event(bad, 2100, content="d")]
            measured = analyze_events(records, 2100)
            self.assertTrue(measured["counter_errors"])
            self.assertFalse(measured["post_first_burst"]["available"])
            item = task("bad-time", [{"completion_tokens": 2100, "wall_started_unix": 100, "cumulative_output_speed": measured}])
            self.assertFalse(summarize_tasks([item], memory_gate=True)["primary_speed_ranking_eligible"])

    def test_missing_continuous_usage_and_final_disagreement_rejected(self):
        records = [event(1, 1, content="a"), event(2, 700, content="b"), event(3, 1400, content="c")]
        self.assertTrue(analyze_events(records, None)["counter_errors"])
        self.assertTrue(analyze_events(records, 1500)["counter_errors"])
        records[1]["event"].pop("usage")
        self.assertTrue(analyze_events(records, 1400)["counter_errors"])

    def test_aggregator_independently_requires_reconciled_valid_count(self):
        value = metric(1, 3, 700, 708)
        value["completion_tokens"] = None
        self.assertFalse(summarize_tasks([task("bad", [value])], memory_gate=True)["primary_speed_ranking_eligible"])
        value["completion_tokens"] = 708
        value["cumulative_output_speed"]["post_first_burst"]["tokens_per_second"] = float("nan")
        self.assertFalse(summarize_tasks([task("bad", [value])], memory_gate=True)["primary_speed_ranking_eligible"])


class InputIdentityTests(unittest.TestCase):
    def setUp(self):
        root = HERE / "test-temp"
        root.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=root)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.a, self.b = self.root / "a", self.root / "b"
        self.build(self.a, "/left/bench", "/left/tasks.json", 2)
        self.build(self.b, "C:\\right\\bench", "C:\\right\\tasks.json", 1)

    def build(self, directory, source, tasks_path, seconds):
        args = {"mode": "bench", "split": "tuning", "categories": "general", "repeats": 1, "concurrency": 1,
                "max_tokens": 2048, "max_turns": 8, "temperature": 0, "tasks_file": tasks_path,
                "engine": "vllm", "model": "alias-a"}
        hashes = {source + "/" + name: "a" * 64 for name in REQUIRED_CODE}
        hashes[tasks_path] = "b" * 64
        manifest = {"args": args, "harness_version": "3-r2", "harness_sha256": "a" * 64, "input_sha256": hashes}
        data = {"mode": "bench", "label": "test", "success_count": 1, "task_count": 1, "success_rate": 1,
                "successful_tasks_per_second": 1 / seconds, "telemetry": {"sampled_peak_gpu_memory_bytes": 1},
                "tasks": [{"id": "one", "repetition": 0, "category": "general", "pass": True, "task_s": seconds, "turn_metrics": []}]}
        write(directory / "manifest.json", manifest)
        write(directory / "summary.json", data)
        write(directory / "one_r0/request.json", {"model": "alias-a", "messages": [{"role": "user", "content": "same task"}],
                                                  "temperature": 0, "max_tokens": 2048, "stream": True,
                                                  "stream_options": {"include_usage": True, "continuous_usage_stats": True}})

    def modify(self, filename, mutate):
        path = self.b / filename
        value = json.loads(path.read_text())
        mutate(value)
        write(path, value)

    def test_relocated_identical_inputs_match(self):
        result = compare([self.a, self.b])["runs"][1]
        self.assertFalse(result["configuration_differences_from_first"])
        self.assertEqual(result["median_paired_task_speedup_vs_first"], 2)

    def test_lexical_dot_segments_in_argument_and_recorded_path_match(self):
        self.modify("manifest.json", lambda value: value["args"].update(tasks_file="C:/right/./nested/../tasks.json"))
        result = compare([self.a, self.b])["runs"][1]
        self.assertEqual(result["median_paired_task_speedup_vs_first"], 2)

    def test_changed_tasks_or_analyzer_blocks_ratio(self):
        original = json.loads((self.b / "manifest.json").read_text())
        for name in ("tasks.json", "agentic_speed.py", "stream_speed.py", "fixtures.py"):
            value = copy.deepcopy(original)
            key = next(key for key in value["input_sha256"] if key.endswith(name))
            value["input_sha256"][key] = "e" * 64
            write(self.b / "manifest.json", value)
            result = compare([self.a, self.b])["runs"][1]
            self.assertTrue(result["configuration_differences_from_first"])
            self.assertIsNone(result["median_paired_task_speedup_vs_first"])

    def test_actual_initial_payload_changes_block_ratio(self):
        self.modify("one_r0/request.json", lambda value: value["messages"][0].update(content="different task"))
        result = compare([self.a, self.b])["runs"][1]
        self.assertIn("initial_payload_hashes", result["input_identity_differences_from_first"])
        self.assertIsNone(result["median_paired_task_speedup_vs_first"])

    def test_server_alias_and_stats_extension_allowed_and_reported(self):
        self.modify("manifest.json", lambda value: value["args"].update(engine="sglang", model="alias-b", server_manifest="/right/server.json"))
        self.modify("manifest.json", lambda value: value["input_sha256"].update({"/right/server.json": "f" * 64}))
        self.modify("one_r0/request.json", lambda value: value.update(model="alias-b", return_spec_tokens_details=True))
        result = compare([self.a, self.b])["runs"][1]
        self.assertEqual(result["median_paired_task_speedup_vs_first"], 2)
        self.assertIn("engine", result["server_setting_differences_from_first"])

    def test_missing_measurement_hash_or_initial_payload_fails_closed(self):
        self.modify("manifest.json", lambda value: value["input_sha256"].pop(next(key for key in value["input_sha256"] if key.endswith("stream_speed.py"))))
        result = compare([self.a, self.b])["runs"][1]
        self.assertIsNone(result["median_paired_task_speedup_vs_first"])
        (self.b / "one_r0/request.json").unlink()
        result = compare([self.a, self.b])["runs"][1]
        self.assertTrue(result["input_identity"]["errors"])


if __name__ == "__main__":
    unittest.main()
