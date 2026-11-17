"""Read-only same-pod comparison, independently rechecking archived raw streams."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def module(path, name, expected):
    assert sha(path) == expected, str(path)
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def text_hash(value):
    return hashlib.sha256((value or "").encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a", required=True)
    parser.add_argument("--b", required=True)
    parser.add_argument("--cache-helper", required=True)
    args = parser.parse_args()
    roots = [Path(args.a).resolve(), Path(args.b).resolve()]
    if (HERE / "analysis.json").exists():
        raise ValueError("Existing evidence: use a fresh copy of this package to reproduce")
    prior = module(REPO / "research/018-chunk512-analysis-v001/analyze_018.py", "reviewed_prior", "aeed165fda6b569035470b53a8e39d314f67b22c4862c5c95a4ce92165d61dcd")
    binder = module(REPO / "matrix-report-v001/report_matrix.py", "reviewed_binder", "6c68263236da78bb6b74f83f7e5dec4e958ec9641e84c3cf18679ae3b3353ea3")
    helper = module(Path(args.cache_helper).resolve(), "reviewed_cache", "dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579")
    replay = module(REPO / "resume-analysis-v001/replay_long_pair.py", "reviewed_replay", "b0f71d0ffe20f41033c0a43c40f98ed52b820089ad1e5e60f7f0b43f5f856177")
    strict = module(REPO / "bench-v3-r2/stream_speed.py", "reviewed_strict", "50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd")
    overlap = module(REPO / "research/agentic015016-analysis-v001/overlap_analysis.py", "reviewed_overlap", "8cdaeec82bdfaa7c7cbabf615af0c00b8503cf338e10c95a842fc8e42bb8ba2f")
    capacity = module(REPO / "bench-v3-r2/capacity_evidence.py", "reviewed_capacity", "f021bf2f86065029369f521d57d1ec4fa16efeebc205ca46a8e79b19fb20a87f")
    comparator = REPO / "speed-compare-v002/compare_speed.py"
    validator = REPO / "cache-control-v002/validate_matrix_streams.py"
    assert sha(comparator) == "bf bdd583c0289e9e0f4c8822e975a74d61e137a1c8482e574a3dbe02073fd103".replace(" ", "")
    assert sha(validator) == "e818b511d3b7765f5561abe1c0655ec04c59044a963f5390f805e99c9e349bc3"
    replay_evidence = [prior.replay_cache(root, binder, helper, replay) for root in roots]
    rows = []
    for condition in ("general-short-c1", "general-short-c2", "reasoning-short-c1", "coding-short-c1", "coding-short-c2", "cold", "warm"):
        long = condition in ("cold", "warm")
        relative = "replay128k-c2-001/" + condition + "/matrix003-reasoning-128k-c2" if long else "matrix003-" + condition
        stages = [root / relative for root in roots]
        comparison_dir = HERE / ("compare-" + condition)
        process = subprocess.run([sys.executable, "-B", str(comparator), *map(str, stages), "--output", str(comparison_dir),
            "--server-inputs-a", str(roots[0] / "inputs-manifest.json"), "--server-inputs-b", str(roots[1] / "inputs-manifest.json"),
            "--model-manifest", str(REPO / "environment/models.lock.json")], capture_output=True, text=True)
        assert process.returncode in (0, 1), process.stderr
        comparison = read(comparison_dir / "comparison.json")
        assert not comparison["global_comparison_issues"], comparison["global_comparison_issues"]
        pair = comparison["pairs"][0]
        expected_pass = condition != "coding-short-c1"
        assert comparison["all_pairs_qualified"] is expected_pass, (condition, pair["comparison_status"])
        sides, identity = [], []
        for index, (root, stage) in enumerate(zip(roots, stages)):
            recorded = root / "replay128k-c2-001" / ("strict-" + condition + ".json") if long else root / ("strict-" + condition + ".json")
            strict_path = HERE / ("strict-recomputed-" + condition + "-" + str(index) + ".json")
            checked = subprocess.run([sys.executable, "-B", str(validator), "--stage-dir", str(stage), "--strict-dir", str(REPO / "bench-v3-r2"), "--output", str(strict_path)], capture_output=True, text=True)
            assert checked.returncode in (0, 1), checked.stderr
            new = read(strict_path)
            assert new["pass"] is (expected_pass or index == 0)
            binding = binder.bind_strict(recorded, stage)
            assert binding["pass"] is (expected_pass or index == 0), binding
            cache = None if long else binder.cache_evidence(stage, "vllm", sha(root / "inputs-manifest.json"), helper)
            if expected_pass:
                assert cache is None or cache["pass"], cache
            group = read(stage / "summary.json")["groups"][0]
            requests, intervals, hashes = [], [], []
            for lane in range(group["concurrency"]):
                directory = stage / group["id"] / ("request_" + str(lane))
                response = read(directory / "response.json")
                metrics = response["metrics"]
                intervals.append((metrics["wall_started_unix"], metrics["wall_finished_unix"]))
                selected = pair["requests"][lane][("a", "b")[index]]
                requests.append({key: selected[key] for key in ("prompt_tokens", "completion_tokens", "finish_reason", "quality", "truncated", "primary_phase", "primary_full", "primary_first512", "speculation")})
                requests[-1].update(lane=lane, ttft_s=metrics["first_output_delta_s"], response_s=metrics["response_s"])
                hashes.append({"request": sha(directory / "request.json"), "response": sha(directory / "response.json"), "stream": sha(directory / "stream.jsonl"),
                               "reasoning_utf8": text_hash(response["message"].get("reasoning_content")), "final_utf8": text_hash(response["message"].get("content"))})
            sides.append({"run": root.name, "strict_binding": binding, "strict_recomputed_path": strict_path.name, "strict_recomputed_sha256": sha(strict_path), "strict_recomputed_pass": new["pass"],
                          "cache": cache, "requests": requests, "hashes": hashes,
                          "overlap": overlap.measure_pair(stage, strict) if group["concurrency"] == 2 else None,
                          "operating_state_in_request_walls": prior.operating_samples(root, intervals)})
        for a, b in zip(sides[0]["hashes"], sides[1]["hashes"]):
            identity.append({"actual_request_bytes_equal": a["request"] == b["request"], "reasoning_bytes_equal": a["reasoning_utf8"] == b["reasoning_utf8"], "final_bytes_equal": a["final_utf8"] == b["final_utf8"]})
        assert all(item["actual_request_bytes_equal"] for item in identity)
        rows.append({"condition": condition, "qualified": expected_pass, "comparison_sha256": sha(comparison_dir / "comparison.json"),
                     "aggregate": pair["phase_aggregate"], "qualified_aggregate_ratio": pair["qualified_aggregate_phase_ratio_b_over_a"], "identity": identity, "sides": sides})
        print(json.dumps({"condition": condition, "qualified": expected_pass, "ratio": pair["qualified_aggregate_phase_ratio_b_over_a"], "request_bytes_equal": True}), flush=True)
    run_evidence = []
    for root in roots:
        folder = root / "capacity"
        cap_summary = read(folder / "summary.json")
        samples = [json.loads(line) for line in (folder / "telemetry.jsonl").read_text().splitlines() if line]
        audited = capacity.audit(cap_summary, samples)
        assert audited == read(folder / "capacity-evidence.json")
        assert audited["strict_sampled_overlap_gate_pass"]
        telemetry = [json.loads(line) for line in (root / "gpu-telemetry.jsonl").read_text().splitlines() if line]
        peak = max(sample["used_bytes"] for sample in telemetry)
        state = read(root / "state.json")
        assert peak == state["sampled_peak_gpu_memory_bytes"] < 70_000_000_000
        assert all(sample["used_bytes"] == sample["nvml_total_minus_free_bytes"] for sample in telemetry)
        run_evidence.append({"run": root.name, "state_sha256": sha(root / "state.json"), "whole_guard_sample_count": len(telemetry), "whole_guard_peak_bytes": peak,
                            "whole_guard_telemetry_sha256": sha(root / "gpu-telemetry.jsonl"), "state": state,
                            "capacity_source_sha256": {name: sha(folder / name) for name in ("summary.json", "telemetry.jsonl", "capacity-evidence.json")},
                            "capacity_audit": audited, "capacity_checks": cap_summary["checks"], "smoke": read(root / "smoke/summary.json"), "smoke_sha256": sha(root / "smoke/summary.json")})
    configs = [read(root / "config.json") for root in roots]
    assert len(configs[0]["command"]) == len(configs[1]["command"])
    differences = [{"index": i, "previous_argument": configs[0]["command"][i-1] if i else None, "016": a, "023": b} for i, (a, b) in enumerate(zip(configs[0]["command"], configs[1]["command"])) if a != b]
    result = {"analysis_sha256": sha(__file__), "runs": list(map(str, roots)), "command_differences": differences, "environment_equal": configs[0]["env"] == configs[1]["env"],
              "config_sha256": [sha(root / "config.json") for root in roots], "replay_cache_evidence": replay_evidence, "stages": rows, "run_evidence": run_evidence,
              "quality_scope": "Original frozen harness semantic gates retained; raw strict stream/capacity/cache checks recomputed or hash-rebound. No model, endpoint, tokenizer, oracle, generated code or tool execution.",
              "acceptance_scope": "Whole request only; no phase acceptance or spec-on/off acceleration claim.",
              "timing_limit": "One same-pod trial per condition. Natural trajectories, output lengths, lead/tail overlap, prefill interference and operating history can differ. No kernel-causal or universal speed claim.",
              "candidate_full_qualification": False, "reason": "Code C1 cap is inconclusive; full agentic breadth, missing matrix stages and held-out final validation remain pending."}
    dump(HERE / "analysis.json", result)


if __name__ == "__main__":
    main()
