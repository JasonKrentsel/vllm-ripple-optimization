import copy
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import read_agentic as reader
import overlap_analysis as overlap


class Tests(unittest.TestCase):
    def test_common_window_uses_only_strictly_inside_observations(self):
        points = [{"time": index, "count": 10*index} for index in range(5)]
        measured = overlap.inside_window(points, 100, 101, 104)
        self.assertTrue(measured["available"])
        self.assertEqual(measured["observed_tokens"], 10)
        self.assertEqual(measured["duration_s"], 1)
        self.assertEqual(measured["points_strictly_inside"], 2)
        self.assertFalse(overlap.inside_window(points, 100, 101, 103)["available"])

    def test_reasoning_mixed_and_boundary_points_excluded(self):
        rows = [{"elapsed_s": index, "event": {"usage": {"completion_tokens": index+1},
                 "choices": [{"delta": {"reasoning_content": "r"}}]}} for index in range(5)]
        rows += [{"elapsed_s": 4.1, "event": {"usage": {"completion_tokens": 5}, "choices": [{"delta": {"content": "answer"}}]}},
                 {"elapsed_s": 5, "event": {"usage": {"completion_tokens": 6}, "choices": [{"delta": {"reasoning_content": "later"}}]}}]
        self.assertEqual([point["count"] for point in overlap.points(rows, "reasoning_inner")], [2, 3])
        self.assertEqual([point["count"] for point in overlap.points(rows, "post_first_burst")], [1, 2, 3, 4, 5, 6])

    def test_exact_tool_input_and_feedback_chain(self):
        initial = [{"role": "user", "content": "fixed task"}]
        message = {"role": "assistant", "content": None, "tool_calls": [{"id": "call0", "function": {"name": "read_file", "arguments": '{"path":"x.py"}'}}]}
        executed = [{"name": "read_file", "arguments": '{"path":"x.py"}', "result": {"content": "initial source"}}]
        result = reader.history_step(initial, message, executed)
        self.assertEqual(result, initial + [message, {"role": "tool", "tool_call_id": "call0", "content": json.dumps(executed[0]["result"])}])
        changed = copy.deepcopy(executed); changed[0]["arguments"] = '{"path":"other.py"}'
        with self.assertRaises(ValueError):
            reader.history_step(initial, message, changed)
        with self.assertRaises(ValueError):
            reader.history_step(initial, message, [])

    def test_nonfinite_diagnostics_never_equal_and_remain_serializable(self):
        self.assertFalse(reader.same(float("nan"), float("nan")))
        self.assertFalse(reader.same(float("inf"), float("inf")))
        json.dumps(reader.safe_json({"invalid": float("nan")}), allow_nan=False)

    def test_initial_read_and_write_effects_match_fixed_exercise(self):
        definition = {"filename": "x.py", "initial": "bug\n"}
        tools = [{"name": "read_file", "arguments": '{"path":"x.py"}', "result": {"content": "bug\n"}},
                 {"name": "write_file", "arguments": '{"path":"x.py","content":"fix"}', "result": {"written": "x.py", "bytes": 3}}]
        reader.file_trace(definition, tools, "fix")
        altered = copy.deepcopy(tools); altered[0]["result"]["content"] = "already fixed"
        with self.assertRaises(ValueError):
            reader.file_trace(definition, altered, "fix")
        tools.append({"name": "write_file", "arguments": '{"path":"blocked.py"}', "result": {"error": "forbidden"}})
        reader.file_trace(definition, tools, "fix")

    def test_missing_and_invalid_archives_distinguished(self):
        missing = {"status": "not_yet_archived", "issues": [], "concurrency": 2}
        self.assertEqual(reader.paired(missing, missing, None)["status"], "not_yet_archived")
        invalid = {**missing, "status": "incomplete_or_invalid", "issues": ["bad evidence"]}
        self.assertEqual(reader.paired(invalid, missing, None)["status"], "comparison_unavailable")

    def test_cache_runtime_error_becomes_invalid_evidence(self):
        with TemporaryDirectory(dir=Path(__file__).resolve().parent) as temporary:
            root = Path(temporary)
            stage = root / "matrix003-agentic-tuning-c1"
            stage.mkdir()
            tasks = root / "tasks.json"
            tasks.write_text("[]", encoding="utf-8")
            args = {"split": "all", "repeats": 1, "concurrency": 1}
            aggregate = {"categories": {}, "all_tasks": {"primary_speed_ranking_eligible": False}}
            for name, value in (("summary.json", {}), ("manifest.json", {"args": args}), ("output-speed.json", aggregate)):
                (stage / name).write_text(json.dumps(value), encoding="utf-8")
            compact = {"input_identity": {"errors": [], "hashes": {"workload/tasks_file": reader.sha(tasks)}},
                       "benchmark_configuration": {}}
            data = {"success_count": 0, "task_count": 0, "tasks": [], "label": "test", "configured_concurrency": 1,
                    "telemetry": {"primary_memory_evidence_complete": True, "primary_memory_source": "nvml_total_minus_free",
                                  "sampled_peak_gpu_memory_bytes": 100}, "sampled_memory_limit_pass": True,
                    "wall_s": 1, "measured_output_speed": aggregate}
            comparator = SimpleNamespace(summarize=lambda path: (compact, data), REQUIRED_CODE=[])
            speed = SimpleNamespace(benchmark_speed=lambda *args: aggregate)
            with patch.object(reader, "cache_evidence", side_effect=RuntimeError("Missing or active request evidence")):
                result = reader.inventory(root, 1, tasks, [comparator, speed, None, None], None)
            self.assertEqual(result["status"], "incomplete_or_invalid")
            self.assertFalse(result["controls_pass"])
            self.assertIn("RuntimeError", result["issues"][0])

    def test_category_ratio_requires_both_quality_and_input_controls(self):
        category = {"offline_verified_category_qualified": True, "primary_qualified_output_tps": 100,
                    "primary_phase": "post_first_burst", "task_pass_count": 4, "phases": {"post_first_burst": {"total_turns": 16}}}
        first = {"concurrency": 1, "status": "archived", "stage": "a", "issues": [], "label": "same-policy",
                 "input_identity": {"initial_served_model_names": {"a": "ripple"}, "initial_payload_hashes": {"a": "hash"}},
                 "cache": {"driver_sha256": "same"}, "categories": {"coding": category}, "tasks": []}
        second = copy.deepcopy(first); second["stage"] = "b"; second["categories"]["coding"]["primary_qualified_output_tps"] = 110
        matched = {"comparison_status": "matched_benchmark_inputs", "input_identity_differences_from_first": {}}
        comparator = SimpleNamespace(compare=lambda paths: {"runs": [{}, matched]})
        result = reader.paired(first, second, comparator)
        self.assertAlmostEqual(result["category_ratios_016_over_015"]["coding"]["ratio_subject_to_external_server_equivalence"], 1.1)
        second["categories"]["coding"]["offline_verified_category_qualified"] = False
        self.assertIsNone(reader.paired(first, second, comparator)["category_ratios_016_over_015"]["coding"]["ratio_subject_to_external_server_equivalence"])
        second["categories"]["coding"]["offline_verified_category_qualified"] = True
        second["label"] = "different-cache-policy"
        self.assertEqual(reader.paired(first, second, comparator)["status"], "comparison_unavailable")


if __name__ == "__main__":
    unittest.main()
