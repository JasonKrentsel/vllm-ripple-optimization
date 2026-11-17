import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import report_matrix as report

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CMP = report.load_module(ROOT / "work/speed-compare-v002/compare_speed.py", "test_frozen_comparator")
FIX = report.load_module(ROOT / "work/speed-compare-v002/test_compare_speed.py", "test_fixture_source")
SPEED = report.load_module(ROOT / "work/speed-bench/stream_speed.py", "test_frozen_phase")
CACHE = report.load_module(ROOT / "outputs/benchmark/cache-control-v001/run_cold_stage.py", "test_frozen_cache")


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


def fixture(root, category="general", concurrency=1, speed=1, reasoning_stream=False):
    group_id = FIX.fixture(root, speed, concurrency)
    prepared, summary = report.read(root / "prepared-cases.json"), report.read(root / "summary.json")
    prepared[0]["category"] = summary["groups"][0]["category"] = category
    summary.update(planned_groups=1, completed_groups=1)
    summary["groups"][0]["speed_ranking_eligible"] = True
    for lane in range(concurrency):
        prepared[0]["requests"][lane]["task"]["category"] = category
        path = root / group_id / ("request_" + str(lane))
        stream = [json.loads(line) for line in (path / "stream.jsonl").read_text().splitlines()]
        if category != "reasoning" and not reasoning_stream:
            for item in stream:
                item["event"]["choices"][0]["delta"] = {"content": "synthetic"}
        (path / "stream.jsonl").write_text("\n".join(json.dumps(item) for item in stream))
        result = summary["groups"][0]["requests"][lane]
        result.update(task_id="test", speed=SPEED.analyze_events(stream, 4400))
        result["primary_phase_tps"] = result["speed"]["reasoning_inner" if category == "reasoning" else "post_first_burst"]["tokens_per_second"]
        write(path / "speed-result.json", result)
        write(path / "response.json", {"metrics": result["metrics"], "message": {"content": "synthetic"}})
    write(root / "prepared-cases.json", prepared)
    write(root / "summary.json", summary)
    return group_id


def strict_file(stage):
    summary = report.read(stage / "summary.json")
    groups = []
    for group in summary["groups"]:
        phase = "reasoning_inner" if group["category"] == "reasoning" else "post_first_burst"
        groups.append({"id": group["id"], "strict_speed_ranking_eligible": True, "original_speed_ranking_eligible": True,
                       "requests": [{"lane": row["lane"], "strict_accounting_eligible": True, "final_usage_reconciled": True,
                                     "errors": [], "phase": phase, "measured_phase": row["speed"][phase]} for row in group["requests"]]})
    raw = {str(stage / "summary.json"): report.sha(stage / "summary.json")}
    for group in groups:
        for request in group["requests"]:
            path = stage / group["id"] / ("request_" + str(request["lane"]))
            raw.update({str(path / name): report.sha(path / name) for name in ("request.json", "response.json", "stream.jsonl")})
    path = stage.parent / ("strict-" + stage.name + ".json")
    write(path, {"pass": True, "validator_sha256": report.STRICT_PIN, "reviewed_analyzer_hashes": report.ANALYZER_PINS,
                 "raw_source_sha256": raw, "groups": groups})
    return path


def cache_files(stage, server_hash):
    folder = stage.parent / ("cache-control-" + stage.name)
    folder.mkdir()
    snapshots = {}
    for index, name in enumerate(("before-idle", "before-reset", "after-reset", "before-stage", "after-stage", "after-stage-settled")):
        text = ('vllm:num_requests_running{model_name="ripple"} 0\n'
                'vllm:num_requests_waiting{model_name="ripple"} 0\n'
                f'vllm:prefix_cache_queries_total{{model_name="ripple"}} {100 if index < 4 else 120}\n'
                'vllm:prefix_cache_hits_total{model_name="ripple"} 0\nprocess_start_time_seconds 1\n')
        (folder / (name + ".prom")).write_text(text)
        snapshots[name] = CACHE.parse_metrics(text, "vllm")
    write(folder / "reset-response.json", {"status": 200, "body": '{"success":true}'})
    write(folder / "auth-inference-without-key.json", {"status": 401})
    write(folder / "auth-inference-with-key.json", {"status": 200})
    write(folder / "summary.json", {"pass": True, "reset_confirmed": True, "stage_started": True, "stage_returncode": 0,
                                    "wrapper_sha256": sorted(report.CACHE_PINS)[0], "engine": "vllm", "stage": report.STAGE.fullmatch(stage.name)[2],
                                    "server_manifest_sha256": server_hash, "process_start_continuity": "passed",
                                    "stage_counter_deltas": CACHE.compare_counters(snapshots["before-stage"], snapshots["after-stage-settled"], "vllm")})


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_existing_comparator_all_categories_c1_c2(self):
        for category in ("general", "coding", "reasoning"):
            for concurrency in (1, 2):
                with self.subTest(category=category, concurrency=concurrency):
                    a, b = self.root / (category + str(concurrency) + "a"), self.root / (category + str(concurrency) + "b")
                    fixture(a, category, concurrency)
                    fixture(b, category, concurrency, 2)
                    result = CMP.compare(a, b)
                    self.assertTrue(result["all_pairs_qualified"], result["global_comparison_issues"])
                    self.assertAlmostEqual(result["pairs"][0]["qualified_aggregate_phase_ratio_b_over_a"], 2)
                    for lane in result["pairs"][0]["requests"]:
                        self.assertEqual(lane["a"]["primary_phase"], "reasoning_inner" if category == "reasoning" else "post_first_burst")

    def test_strict_bound_to_actual_bytes(self):
        stage = self.root / "matrix003-general-short-c1"
        group = fixture(stage)
        path = strict_file(stage)
        self.assertTrue(report.bind_strict(path, stage)["pass"])
        (stage / group / "request_0/stream.jsonl").write_text("changed")
        self.assertFalse(report.bind_strict(path, stage)["pass"])

    def test_strict_cannot_omit_lane(self):
        stage = self.root / "matrix003-general-short-c2"
        fixture(stage, concurrency=2)
        path = strict_file(stage)
        obj = report.read(path)
        obj["groups"][0]["requests"].pop()
        write(path, obj)
        self.assertFalse(report.bind_strict(path, stage)["pass"])

    def test_strict_contradictory_top_pass_rejected(self):
        stage = self.root / "matrix003-general-short-c1"
        fixture(stage)
        for field, value in (("strict_accounting_eligible", False), ("final_usage_reconciled", False),
                             ("errors", ["invalid final count"]), ("phase", "reasoning_inner")):
            path = strict_file(stage)
            obj = report.read(path)
            obj["groups"][0]["requests"][0][field] = value
            write(path, obj)
            self.assertFalse(report.bind_strict(path, stage)["pass"], field)
        path = strict_file(stage)
        obj = report.read(path)
        obj["groups"][0]["strict_speed_ranking_eligible"] = False
        write(path, obj)
        self.assertFalse(report.bind_strict(path, stage)["pass"])

    def test_malformed_sibling_and_strict_shapes_are_controlled(self):
        stage = self.root / "matrix003-general-short-c1"
        fixture(stage)
        path = strict_file(stage)
        write(self.root / "strict-unrelated.json", None)
        self.assertTrue(report.find_strict(stage)["pass"])
        for value in (None, [], {"pass": True, "raw_source_sha256": [], "groups": []}):
            write(path, value)
            self.assertFalse(report.bind_strict(path, stage)["pass"])
            self.assertFalse(report.find_strict(stage)["pass"])

    def test_real_frozen_validator_output_binds(self):
        stage = self.root / "matrix003-general-short-c1"
        fixture(stage, reasoning_stream=True)
        path = self.root / "strict-actual-validator.json"
        completed = subprocess.run([sys.executable, "-B", str(ROOT / "outputs/benchmark/cache-control-v001/validate_matrix_streams.py"),
                                    "--stage-dir", str(stage), "--strict-dir", str(ROOT / "outputs/benchmark-design/bench-v3-r2"),
                                    "--output", str(path)], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertTrue(report.bind_strict(path, stage)["pass"])

    def test_cache_rechecks_full_counter_coverage(self):
        stage = self.root / "matrix002-general-short-c1"
        stage.mkdir()
        cache_files(stage, "a" * 64)
        self.assertTrue(report.cache_evidence(stage, "vllm", "a" * 64, CACHE)["pass"])
        path = self.root / ("cache-control-" + stage.name) / "after-reset.prom"
        path.write_text('\n'.join(line for line in path.read_text().splitlines() if "prefix_cache" not in line))
        self.assertFalse(report.cache_evidence(stage, "vllm", "a" * 64, CACHE)["pass"])

    def test_full_inventory_pass_then_missing_strict_fails(self):
        stage = self.root / "matrix003-general-short-c1"
        fixture(stage, reasoning_stream=True)
        server = self.root / "inputs-manifest.json"
        write(server, {"files": []})
        manifest = report.read(stage / "manifest.json")
        manifest["args"].update(engine="vllm", server_manifest=str(server))
        manifest["input_sha256"][str(server)] = report.sha(server)
        write(stage / "manifest.json", manifest)
        path = strict_file(stage)
        cache_files(stage, report.sha(server))
        row = report.inventory_stage(stage, self.root, CMP, CACHE)
        self.assertTrue(row["qualified"], row)
        request = row["requests"][0]
        self.assertEqual(request["primary_phase"], "post_first_burst")
        self.assertTrue(request["secondary_reasoning"]["full_interior"]["available"])
        self.assertTrue(request["secondary_reasoning"]["first512"]["available"])
        path.rename(path.with_suffix(".missing"))
        row = report.inventory_stage(stage, self.root, CMP, CACHE)
        self.assertFalse(row["qualified"])
        self.assertFalse(row["gates"]["strict_stream"])
        self.assertTrue(row["quality_pass"])

    def test_empty_run_keeps_all_planned_cases(self):
        plan = report.read(ROOT / "outputs/benchmark/matrix-plan-003/matrix.json")
        result = report.inventory(self.root, CMP, CACHE, plan)
        self.assertEqual(len(result["stages"]), 8)
        self.assertTrue(all(row["status"] == "missing" for row in result["stages"]))

    def test_nonfinite_wall_never_qualifies(self):
        request = {"primary_full": {"available": True, "duration_s": 1, "tokens_per_second": 10, "observed_tokens": 10, "start_s": 1, "end_s": 2}, "_wall_started_unix": float("nan")}
        self.assertFalse(report.valid_phase(request))
        self.assertFalse(report.finite(10**400))
        safe = report.json_safe({"rate": float("nan")})
        self.assertIn("invalid_nonfinite_value", safe["rate"])
        json.dumps(safe, allow_nan=False)


if __name__ == "__main__":
    unittest.main()
