"""CPU-only identity, qualification and burst-window tests."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare_speed import MEASUREMENT_FILES, compare
from reasoning_windows import analyze


HERE = Path(__file__).resolve().parent


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def event(seconds, count, reasoning=None, content=None):
    delta = {}
    if reasoning is not None:
        delta["reasoning_content"] = reasoning
    if content is not None:
        delta["content"] = content
    return {"elapsed_s": seconds, "event": {"choices": [{"index": 0, "delta": delta}], "usage": {"completion_tokens": count}}}


def fixture(root, speed=1, concurrency=1, offset=0):
    task = {"id": "test", "category": "reasoning", "checker": "external"}
    group_id = f"test-short-c{concurrency}-r0"
    group = {"id": group_id, "category": "reasoning", "context": "short", "concurrency": concurrency, "repeat": 0, "requests": []}
    hashes = {"/bundle/" + name: ("d" * 64) for name in MEASUREMENT_FILES}
    hashes.update({"/models/tokenizer.json": "a" * 64, "/models/tokenizer_config.json": "b" * 64, "/cases/oracle.py": "c" * 64})
    args = {"engine": "sglang", "force_length": False, "window_tokens": 512, "min_reasoning_tokens": 1024,
            "cache_label": "cold", "memory_limit_bytes": 70000000000, "server_manifest": None}
    write(root / "manifest.json", {"args": args, "input_sha256": hashes})
    result_group = {key: value for key, value in group.items() if key != "requests"}
    result_group["requests"] = []
    for lane in range(concurrency):
        messages = [{"role": "user", "content": "Solve the fixed test, lane" + str(lane)}]
        group["requests"].append({"task": task, "messages": messages, "max_tokens": 16384, "local_prompt_tokens": 20})
        request = {"messages": messages, "max_tokens": 16384, "temperature": 0, "model": "ripple", "stream": True,
                   "stream_options": {"include_usage": True, "continuous_usage_stats": True}, "return_spec_tokens_details": True}
        directory = root / group_id / f"request_{lane}"
        write(directory / "request.json", request)
        events = [event(10 + index / speed, (index + 1) * 128, reasoning="x") for index in range(34)]
        events.append(event(50 / speed + 10, 4400, content="answer"))
        (directory / "stream.jsonl").write_text("\n".join(json.dumps(item) for item in events), encoding="utf-8")
        analysis = analyze(events, 4400)
        full, fixed = analysis["full_interior"], analysis["first_fixed_window"]
        stored = {**full, "fixed_target_tokens": 512, "fixed_window_complete": fixed["available"],
                  "fixed_window_tps": fixed.get("tokens_per_second")}
        result = {"lane": lane, "quality": {"status": "pass", "pass": True}, "speed": {"reasoning_inner": stored},
                  "actual_token_window_pass": True, "server_prompt_matches_local": True, "local_prompt_tokens": 20,
                  "speed_eligible_before_memory_gate": True, "server_reasoning_tokens": 4352, "reasoning_character_count": 34,
                  "metrics": {"completion_tokens": 4400, "finish_reason": "stop", "saw_done": True, "error": None,
                              "usage": {"completion_tokens": 4400, "prompt_tokens": 20},
                              "wall_started_unix": 1000 + (offset if lane else 0),
                              "speculation_active": True, "speculative_decoding": {"num_accepted_draft_tokens": 1000}}}
        result_group["requests"].append(result)
        write(directory / "speed-result.json", result)
    write(root / "prepared-cases.json", [group])
    write(root / "summary.json", {"groups": [result_group], "memory_gate_pass": True,
                                  "telemetry": {"primary_memory_evidence_complete": True,
                                                "primary_memory_source": "nvml_total_minus_free",
                                                "sampled_peak_gpu_memory_bytes": 68000000000, "fallback_memory_samples": 0}})
    return group_id


def change(path, operation):
    value = json.loads(path.read_text())
    operation(value)
    write(path, value)


class CompareTests(unittest.TestCase):
    def setUp(self):
        temp_root = HERE / "test-temp"
        temp_root.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=temp_root)
        self.addCleanup(self.temp.cleanup)
        self.a, self.b = Path(self.temp.name) / "a", Path(self.temp.name) / "b"

    def test_valid_pair_actual_first_burst_and_full_rates(self):
        fixture(self.a)
        fixture(self.b, speed=2)
        result = compare(self.a, self.b)
        self.assertTrue(result["all_pairs_qualified"])
        request = result["pairs"][0]["requests"][0]
        self.assertEqual(request["qualified_full_phase_ratio_b_over_a"], 2)
        self.assertEqual(request["qualified_first512_ratio_b_over_a"], 2)
        self.assertEqual(request["a"]["primary_full"]["first_count"], 256)
        self.assertEqual(request["a"]["speculation"]["scope"], "whole request only; never reasoning-phase acceptance")

    def test_payload_messages_cap_and_temperature_mismatches_rejected(self):
        group = fixture(self.a)
        fixture(self.b)
        path = self.b / group / "request_0/request.json"
        original = json.loads(path.read_text())
        for key, value in (("messages", [{"role": "user", "content": "Different"}]), ("temperature", 1), ("max_tokens", 16383)):
            edited = {**original, key: value}
            write(path, edited)
            pair = compare(self.a, self.b)["pairs"][0]["requests"][0]
            self.assertEqual(pair["comparison_status"], "comparison_unavailable")
            self.assertIsNone(pair["observed_full_phase_ratio_b_over_a"])

    def test_hash_mismatch_missing_hash_and_allowed_engine_difference(self):
        fixture(self.a)
        fixture(self.b)
        path = self.b / "manifest.json"
        original = json.loads(path.read_text())
        for hash_key in ("/models/tokenizer.json", "/bundle/stream_speed.py"):
            edited = copy.deepcopy(original)
            edited["input_sha256"][hash_key] = "e" * 64
            write(path, edited)
            self.assertEqual(compare(self.a, self.b)["pairs"][0]["comparison_status"], "comparison_unavailable")
        edited = copy.deepcopy(original)
        del edited["input_sha256"]["/models/tokenizer_config.json"]
        write(path, edited)
        self.assertTrue(compare(self.a, self.b)["global_comparison_issues"])
        edited = copy.deepcopy(original)
        edited["args"]["engine"] = "vllm"
        edited["args"]["server_manifest"] = "/serverB.json"
        write(path, edited)
        group = json.loads((self.b / "prepared-cases.json").read_text())[0]["id"]
        change(self.b / group / "request_0/request.json", lambda value: value.pop("return_spec_tokens_details"))
        result = compare(self.a, self.b)
        self.assertTrue(result["all_pairs_qualified"])
        self.assertIn("engine", result["run_argument_differences"])

    def test_truncation_and_wrong_answer_remain_visible_not_qualified(self):
        fixture(self.a)
        fixture(self.b)
        def truncate(value):
            request = value["groups"][0]["requests"][0]
            request["quality"] = {"status": "inconclusive", "pass": False}
            request["metrics"]["finish_reason"] = "length"
        change(self.b / "summary.json", truncate)
        pair = compare(self.a, self.b)["pairs"][0]["requests"][0]
        self.assertEqual(pair["comparison_status"], "matched_not_qualified")
        self.assertTrue(pair["b"]["truncated"])
        self.assertIsNone(pair["qualified_full_phase_ratio_b_over_a"])
        self.assertEqual(pair["observed_full_phase_ratio_b_over_a"], 1)
        def fail(value):
            request = value["groups"][0]["requests"][0]
            request["quality"] = {"status": "fail", "pass": False}
            request["metrics"]["finish_reason"] = "stop"
        change(self.b / "summary.json", fail)
        self.assertFalse(compare(self.a, self.b)["all_pairs_qualified"])

    def test_missing_case_retained_and_memory_fallback_cannot_qualify(self):
        fixture(self.a)
        fixture(self.b)
        change(self.b / "summary.json", lambda value: value["telemetry"].update(primary_memory_source="nvidia_smi_used_fallback"))
        result = compare(self.a, self.b)
        self.assertFalse(result["memory"]["b"]["pass"])
        self.assertEqual(result["pairs"][0]["comparison_status"], "matched_not_qualified")
        write(self.b / "prepared-cases.json", [])
        change(self.b / "summary.json", lambda value: value.update(groups=[]))
        result = compare(self.a, self.b)
        self.assertEqual(len(result["pairs"]), 1)
        self.assertEqual(result["pairs"][0]["comparison_status"], "comparison_unavailable")

    def test_c2_nonoverlap_is_not_qualified(self):
        fixture(self.a, concurrency=2)
        fixture(self.b, concurrency=2, offset=100)
        pair = compare(self.a, self.b)["pairs"][0]
        self.assertEqual(pair["comparison_status"], "matched_not_qualified")
        self.assertEqual(pair["phase_aggregate"]["b"]["all_request_phase_overlap_s"], 0)
        self.assertIsNone(pair["qualified_aggregate_phase_ratio_b_over_a"])
        self.assertTrue(all(request["qualified_full_phase_ratio_b_over_a"] is None for request in pair["requests"]))

    def test_cli_outputs_json_markdown_csv(self):
        fixture(self.a)
        fixture(self.b, speed=2)
        out = Path(self.temp.name) / "comparison"
        process = subprocess.run([sys.executable, str(HERE / "compare_speed.py"), str(self.a), str(self.b), "--output", str(out)], capture_output=True, text=True)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertTrue((out / "comparison.md").is_file())
        self.assertIn("midpoint_fraction", (out / "reasoning-windows.csv").read_text())
        result = json.loads((out / "comparison.json").read_text())
        self.assertIn("compare_speed.py", result["offline_analysis_code_sha256"])


class WindowsTests(unittest.TestCase):
    def test_duplicate_shared_boundary_and_overshoot_no_interpolation(self):
        records = [event(10 + i, (i + 1) * 300, reasoning="x") for i in range(15)]
        records += [event(25, 4800, reasoning="boundary"), event(25.01, 4800, content="final"), event(30, 4900, content="done")]
        result = analyze(records, 4900, target_tokens=1024)
        self.assertEqual(result["full_interior"]["first_count"], 600)
        self.assertEqual(result["full_interior"]["last_count"], 4200)
        self.assertEqual(len(result["windows"]), 3)
        self.assertTrue(all(window["observed_tokens"] == 1200 for window in result["windows"]))
        self.assertTrue(all(window["duration_s"] == 4 for window in result["windows"]))
        self.assertEqual(result["windows"][0]["last_count"], result["windows"][1]["first_count"])
        self.assertEqual(result["window_summary"]["median_tps"], 300)
        self.assertEqual(result["first_fixed_window"]["observed_tokens"], 600)

    def test_incomplete_tail_excluded_and_speed_transition_visible(self):
        records = [event(i if i < 6 else 6 + (i - 6) / 2, (i + 1) * 300, reasoning="x") for i in range(16)]
        result = analyze(records, 4800, target_tokens=1024)
        self.assertEqual(result["incomplete_tail"]["observed_tokens"], 300)
        self.assertFalse(result["incomplete_tail"]["included_in_window_percentiles"])
        self.assertLess(result["window_summary"]["p10_tps"], result["window_summary"]["p90_tps"])
        self.assertEqual(result["position_summaries"]["early"]["window_count"], 1)

    def test_invalid_counts_and_timestamps_rejected(self):
        records = [event(i, i * 300, reasoning="x") for i in range(1, 10)]
        records[4]["event"]["usage"]["completion_tokens"] = 1
        self.assertFalse(analyze(records, 2700)["full_interior"]["available"])
        records[4] = event(.1, 1500, reasoning="x")
        self.assertTrue(analyze(records, 2700)["counter_errors"])
        self.assertFalse(analyze([event(1, 1, reasoning="one")], 1)["full_interior"]["available"])


if __name__ == "__main__":
    unittest.main()
