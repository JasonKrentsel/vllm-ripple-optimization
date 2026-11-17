"""CPU-only cumulative accounting, overlap and actual tool-loop checks."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agentic_speed import benchmark_speed, phase_summary, summarize_tasks, write_reports
from fixtures import CODE_TASKS
from ripple_bench import Client, agent_task
from stream_speed import analyze_events


HERE = Path(__file__).resolve().parent


def event(t, count, reasoning=None, content=None):
    delta = {}
    if reasoning is not None:
        delta["reasoning_content"] = reasoning
    if content is not None:
        delta["content"] = content
    return {"elapsed_s": t, "event": {"choices": [{"index": 0, "delta": delta}], "usage": {"completion_tokens": count}}}


def metric(start, end, tokens, completion, wall=100, reasoning=True):
    rate = {"available": True, "start_s": start, "end_s": end,
            "observed_tokens": tokens, "duration_s": end - start,
            "tokens_per_second": tokens / (end - start), "fixed_window_complete": tokens >= 512}
    return {"completion_tokens": completion, "wall_started_unix": wall,
            "first_reasoning_delta_s": start if reasoning else None,
            "cumulative_output_speed": {"counter_errors": [], "final_usage_reconciled": True, "post_first_burst": rate,
                                        "reasoning_inner": rate if reasoning else {"available": False},
                                        "reasoning_only_counter_points": 4 if reasoning else 0}}


def task(name, metrics, start=100, end=120, passed=True, category="coding", tools=None):
    return {"id": name, "category": category, "pass": passed, "turn_metrics": metrics,
            "wall_started_unix": start, "wall_finished_unix": end, "tools_executed": tools or []}


class AgenticSpeedTests(unittest.TestCase):
    def tempdir(self):
        root = HERE / "test-temp"
        root.mkdir(exist_ok=True)
        result = tempfile.TemporaryDirectory(dir=root)
        self.addCleanup(result.cleanup)
        return Path(result.name)

    def test_first_burst_and_duplicate_reasoning_content_boundary(self):
        records = [event(10, 8, reasoning="first"), event(11, 16, reasoning="a"),
                   event(12, 24, reasoning="b"), event(13, 32, reasoning="c"),
                   event(14, 40, reasoning="last"), event(15, 48, reasoning="mixed"),
                   event(15.01, 48, content="final"), event(16, 56, content="end")]
        measured = analyze_events(records, 56, 8)
        self.assertEqual(measured["post_first_burst"]["observed_tokens"], 48)
        self.assertEqual(measured["reasoning_inner"]["observed_tokens"], 16)
        self.assertEqual(measured["reasoning_inner"]["duration_s"], 2)
        self.assertEqual(measured["reasoning_inner"]["tokens_per_second"], 8)

    def test_c2_active_union_is_not_sum_of_service_durations(self):
        tasks = [task("a", [metric(1, 3, 600, 608)], end=105),
                 task("b", [metric(2, 4, 900, 908)], end=105)]
        result = summarize_tasks(tasks, configured_concurrency=2, memory_gate=True)
        rate = result["phases"]["post_first_burst"]
        self.assertEqual(rate["active_interval_union_s"], 3)
        self.assertEqual(rate["sum_turn_generation_s"], 4)
        self.assertEqual(rate["aggregate_active_output_tps"], 500)
        self.assertEqual(rate["pooled_per_turn_output_tps"], 375)
        self.assertEqual(rate["concurrency"]["seconds_with_at_least_two_output_spans"], 1)
        self.assertTrue(result["primary_speed_ranking_eligible"])
        self.assertEqual(result["actual_completion_tokens_per_task_wall_envelope_second"], 1516 / 5)

    def test_tool_idle_is_separate_from_active_generation(self):
        tools = [{"wall_started_unix": 103, "wall_finished_unix": 110}]
        item = task("actual_loop", [metric(1, 3, 20, 21), metric(11, 13, 20, 21)], end=114, tools=tools)
        result = summarize_tasks([item], memory_gate=True)
        rate = result["phases"]["post_first_burst"]
        self.assertEqual(rate["aggregate_active_output_tps"], 10)
        self.assertEqual(rate["active_interval_union_s"], 4)
        self.assertEqual(rate["generation_envelope_s"], 12)
        self.assertEqual(result["actual_completion_tokens_per_task_wall_envelope_second"], 3)
        self.assertEqual(result["tool_execution_union_s"], 7)
        self.assertFalse(result["primary_speed_ranking_eligible"], "No sustained512-token window")

    def test_failed_missing_single_burst_and_absent_reasoning_retained(self):
        one_burst = {"completion_tokens": 10, "wall_started_unix": 100, "first_reasoning_delta_s": None,
                     "cumulative_output_speed": analyze_events([event(1, 10, content="all at once")], 10)}
        item = task("failed", [metric(1, 3, 600, 608, reasoning=False), one_burst], passed=False)
        result = summarize_tasks([item], memory_gate=True)
        rate = result["phases"]["post_first_burst"]
        self.assertEqual(rate["measured_turns"], 1)
        self.assertEqual(rate["total_turns"], 2)
        self.assertEqual(rate["actual_all_turn_completion_tokens"], 618)
        self.assertEqual(rate["aggregate_active_output_tps"], 300)
        self.assertIsNone(rate["complete_coverage_aggregate_active_output_tps"])
        self.assertFalse(result["primary_speed_ranking_eligible"])
        self.assertEqual(result["phases"]["reasoning_inner"]["turns_without_this_phase"], 2)

    def test_counter_errors_never_enter_rate_aggregate(self):
        broken = metric(1, 3, 600, 608)
        broken["cumulative_output_speed"]["counter_errors"] = ["Cumulative completion count decreased"]
        result = phase_summary([task("bad", [broken])], "post_first_burst")
        self.assertFalse(result["available"])
        self.assertIsNone(result["aggregate_active_output_tps"])
        self.assertEqual(len(result["unmeasured_turns"]), 1)

    def test_category_reporting_c1_c2_and_memory_gate(self):
        tasks = [task("reason1", [metric(1, 3, 600, 608)], category="reasoning"),
                 task("code1", [metric(11, 13, 600, 608)], category="coding")]
        result = benchmark_speed(tasks, 2, True, 25)
        self.assertEqual(result["categories"]["reasoning"]["primary_phase"], "reasoning_inner")
        self.assertFalse(result["categories"]["reasoning"]["primary_overlap_gate_pass"])
        self.assertFalse(result["categories"]["coding"]["primary_speed_ranking_eligible"])
        self.assertEqual(result["actual_completion_tokens_per_suite_wall_second"], 1216 / 25)
        self.assertFalse(benchmark_speed(tasks, 1, False, 25)["categories"]["coding"]["primary_speed_ranking_eligible"])

    def test_real_client_tool_loop_requests_continuous_usage_and_executes_worker(self):
        exercise = CODE_TASKS[0]
        solution = "def shipping_cost(weight, zone):\n    if weight == 0: return 0\n    return 5 + 2 * ((weight - 1) // 500) + (7 if zone == 'remote' else 0)\n"
        calls = [("read_file", {"path": exercise["filename"]}),
                 ("write_file", {"path": exercise["filename"], "content": solution}),
                 ("run_tests", {})]
        payloads = []
        def urlopen(request, timeout):
            payload = json.loads(request.data)
            payloads.append(payload)
            index = len(payloads) - 1
            self.assertEqual(payload["stream_options"], {"include_usage": True, "continuous_usage_stats": True})
            deltas = [(2, {"reasoning_content": "r1"}), (4, {"reasoning_content": "r2"}),
                      (6, {"reasoning_content": "r3"}), (8, {"reasoning_content": "r4"}),
                      (10, {"reasoning_content": "boundary"})]
            if index < 3:
                name, args = calls[index]
                arguments = json.dumps(args)
                split = len(arguments) // 2
                deltas += [(10, {"tool_calls": [{"index": 0, "id": "call" + str(index), "type": "function",
                                                 "function": {"name": name, "arguments": arguments[:split]}}]}),
                           (14, {"tool_calls": [{"index": 0, "function": {"arguments": arguments[split:]}}]})]
                finish = "tool_calls"
            else:
                deltas += [(10, {"content": "Done"}), (14, {"content": " and verified."})]
                finish = "stop"
            events = [{"choices": [{"index": 0, "delta": delta}], "usage": {"prompt_tokens": 100, "completion_tokens": count}}
                      for count, delta in deltas]
            events += [{"choices": [{"index": 0, "delta": {}, "finish_reason": finish}], "usage": {"prompt_tokens": 100, "completion_tokens": 16}}]
            return io.BytesIO(("".join("data: " + json.dumps(event) + "\n\n" for event in events) + "data: [DONE]\n\n").encode())
        with patch("urllib.request.urlopen", side_effect=urlopen):
            output = self.tempdir()
            result = agent_task(Client("http://127.0.0.1:1", "mock"), exercise, output, max_tokens=2048)
        self.assertTrue(result["pass"])
        self.assertEqual(result["turns"], 4)
        self.assertEqual([row["name"] for row in result["tools_executed"]], ["read_file", "write_file", "run_tests"])
        self.assertTrue(result["tools_executed"][-1]["result"]["pass"])
        self.assertTrue(all(row["duration_s"] >= 0 for row in result["tools_executed"]))
        for metric_value in result["turn_metrics"]:
            self.assertEqual(metric_value["cumulative_output_speed"]["post_first_burst"]["observed_tokens"], 14)
            self.assertEqual(metric_value["cumulative_output_speed"]["reasoning_inner"]["observed_tokens"], 2)
        self.assertEqual(result["measured_output_speed"]["phases"]["post_first_burst"]["observed_tokens"], 56)
        self.assertEqual(result["measured_output_speed"]["phases"]["post_first_burst"]["actual_all_turn_completion_tokens"], 64)
        self.assertTrue(any(message.get("role") == "tool" for message in payloads[-1]["messages"]))

    def test_frozen_tasks_worker_and_analyzer_bytes_preserved(self):
        origin = json.loads((HERE / "origin-manifest.json").read_text(encoding="utf-8-sig"))
        for name, expected in origin["unchanged_files"].items():
            self.assertEqual(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), expected)
        self.assertEqual(hashlib.sha256((HERE / "stream_speed_v1.py").read_bytes()).hexdigest(), origin["frozen_stream_analyzer_sha256"])

    def test_report_exports_keep_active_and_wall_metrics_separate(self):
        tasks = [task("reason1", [metric(1, 3, 600, 608)], category="reasoning")]
        report = {"tasks": tasks, "measured_output_speed": benchmark_speed(tasks, 1, True, 25)}
        output = self.tempdir()
        write_reports(output, report)
        data = json.loads((output / "output-speed.json").read_text())
        self.assertEqual(data["categories"]["reasoning"]["primary_qualified_output_tps"], 300)
        self.assertEqual(data["actual_completion_tokens_per_suite_wall_second"], 608 / 25)
        self.assertIn("pooled_per_turn_output_tps", (output / "output-speed-categories.csv").read_text())
        self.assertIn("reasoning_inner_observed_tokens", (output / "output-speed-turns.csv").read_text())


if __name__ == "__main__":
    unittest.main()
