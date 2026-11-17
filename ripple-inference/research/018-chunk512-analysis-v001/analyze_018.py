"""Inspect three saved matched stages; no inference, tools, or server changes."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def text_hash(value):
    return hashlib.sha256((value or "").encode()).hexdigest()


def module(path, name, expected):
    assert sha(path) == expected, "Source identity changed: " + str(path)
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def operating_samples(root, intervals):
    path = root / "gpu-telemetry.jsonl"
    samples = [json.loads(line) for line in path.read_text().splitlines() if line]
    selected = [s for s in samples if s.get("operating_state") and any(a <= s["unix_time"] <= b for a, b in intervals)]
    values = {}
    for key in ("power_mw", "power_limit_mw", "temperature_c", "sm_clock_mhz", "memory_clock_mhz"):
        data = [s["operating_state"][key] for s in selected if isinstance(s["operating_state"].get(key), (int, float))]
        values[key] = {"samples": len(data), "min": min(data), "median": statistics.median(data), "max": max(data)} if data else None
    return {"source_sha256": sha(path), "request_wall_scope_only": True, "sample_count": len(selected), "values": values}


def replay_cache(root, binder, helper, replay):
    folder = root / "replay128k-c2-001"
    summary = read(folder / "summary.json")
    assert summary["wrapper_sha256"] == sha(REPO / "resume-analysis-v001/replay_long_pair.py")
    assert summary["pass"] is True and summary["exact_payload_identity_pass"] is True
    cold_stage = folder / "cold/matrix003-reasoning-128k-c2"
    cold = binder.cache_evidence(cold_stage, "vllm", sha(root / "inputs-manifest.json"), helper)
    assert cold["pass"], cold
    snapshots = []
    for name in ("before-replay", "after-replay", "after-replay-settled"):
        parsed = helper.parse_metrics((folder / "warm-cache-evidence" / (name + ".prom")).read_text(), "vllm")
        helper.require_idle(parsed, "vllm")
        snapshots.append((name, parsed))
    transitions = replay.checked_transitions(helper, snapshots)
    assert transitions == summary["warm_counter_transitions"]
    starts = [helper.selected_values(value, ("process_start_time_seconds",)) for _, value in snapshots]
    assert all(starts) and all(value == starts[0] for value in starts)
    deltas = helper.compare_counters(snapshots[0][1], snapshots[-1][1], "vllm")
    assert deltas == summary["warm_counter_deltas"]
    return {"pass": True, "summary_sha256": sha(folder / "summary.json"), "cold": cold,
            "warm_transitions": transitions, "warm_counter_deltas": deltas,
            "cold_label": summary["cold_label"], "warm_label": summary["replay_label"],
            "per_lane_cached_count_proof": summary["both_lanes_reported_positive_cached_tokens"],
            "process_continuity": summary["process_continuity"],
            "post_return_counter_change_observed": summary["post_return_counter_change_observed"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a", required=True)
    parser.add_argument("--b", required=True)
    parser.add_argument("--cache-helper", required=True)
    args = parser.parse_args()
    roots = [Path(args.a).resolve(), Path(args.b).resolve()]
    binder = module(REPO / "matrix-report-v001/report_matrix.py", "chunk_binder", "6c68263236da78bb6b74f83f7e5dec4e958ec9641e84c3cf18679ae3b3353ea3")
    helper = module(Path(args.cache_helper).resolve(), "chunk_cache", "dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579")
    replay = module(REPO / "resume-analysis-v001/replay_long_pair.py", "chunk_replay", "b0f71d0ffe20f41033c0a43c40f98ed52b820089ad1e5e60f7f0b43f5f856177")
    strict = module(REPO / "bench-v3-r2/stream_speed.py", "chunk_strict", "50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd")
    overlap = module(REPO / "research/agentic015016-analysis-v001/overlap_analysis.py", "chunk_overlap", "8cdaeec82bdfaa7c7cbabf615af0c00b8503cf338e10c95a842fc8e42bb8ba2f")
    cache = [replay_cache(root, binder, helper, replay) for root in roots]
    rows = []
    for condition in ("short", "cold", "warm"):
        compared_path = HERE / ("compare-" + condition) / "comparison.json"
        compared = read(compared_path)
        assert compared["all_pairs_qualified"] and not compared["global_comparison_issues"]
        pair = compared["pairs"][0]
        relative = "matrix003-reasoning-short-c1" if condition == "short" else "replay128k-c2-001/" + condition + "/matrix003-reasoning-128k-c2"
        sides, identity = [], []
        for index, root in enumerate(roots):
            stage = root / relative
            strict_path = root / "strict-reasoning-short-c1.json" if condition == "short" else root / "replay128k-c2-001" / ("strict-" + condition + ".json")
            binding = binder.bind_strict(strict_path, stage)
            assert binding["pass"], binding
            short_cache = binder.cache_evidence(stage, "vllm", sha(root / "inputs-manifest.json"), helper) if condition == "short" else None
            assert short_cache is None or short_cache["pass"]
            group = read(stage / "summary.json")["groups"][0]
            requests, intervals, hashes = [], [], []
            for lane, recorded in enumerate(group["requests"]):
                directory = stage / group["id"] / ("request_" + str(lane))
                response = read(directory / "response.json")
                metrics = response["metrics"]
                intervals.append((metrics["wall_started_unix"], metrics["wall_finished_unix"]))
                selected = pair["requests"][lane][("a", "b")[index]]
                requests.append({"lane": lane, "prompt_tokens": selected["prompt_tokens"], "completion_tokens": selected["completion_tokens"],
                                 "finish_reason": selected["finish_reason"], "quality": selected["quality"]["status"],
                                 "ttft_s": metrics["first_output_delta_s"], "wall_started_unix": metrics["wall_started_unix"],
                                 "response_s": metrics["response_s"], "phase_full": selected["primary_full"],
                                 "phase_first512": selected["primary_first512"], "whole_request_speculation": selected["speculation"]})
                hashes.append({"request": sha(directory / "request.json"), "response": sha(directory / "response.json"), "stream": sha(directory / "stream.jsonl"),
                               "reasoning_utf8": text_hash(response["message"].get("reasoning_content")), "final_utf8": text_hash(response["message"].get("content"))})
            sides.append({"run": root.name, "strict_binding": binding, "short_cache": short_cache, "requests": requests, "hashes": hashes,
                          "overlap": overlap.measure_pair(stage, strict) if condition != "short" else None,
                          "operating_state_in_request_walls": operating_samples(root, intervals)})
        for a, b in zip(sides[0]["hashes"], sides[1]["hashes"]):
            identity.append({"actual_request_bytes_equal": a["request"] == b["request"], "reasoning_bytes_equal": a["reasoning_utf8"] == b["reasoning_utf8"], "final_bytes_equal": a["final_utf8"] == b["final_utf8"]})
        assert all(item["actual_request_bytes_equal"] for item in identity)
        rows.append({"condition": condition, "comparison_source_sha256": sha(compared_path), "stage_controls_pass": True,
                     "aggregate": pair["phase_aggregate"], "aggregate_ratio": pair["qualified_aggregate_phase_ratio_b_over_a"], "identity": identity, "sides": sides})
    configs = [read(root / "config.json") for root in roots]
    differences = [{"index": i, "previous_argument": configs[0]["command"][i-1] if i else None, "016": a, "018": b}
                   for i, (a, b) in enumerate(zip(configs[0]["command"], configs[1]["command"])) if a != b]
    assert len(configs[0]["command"]) == len(configs[1]["command"]) and configs[0]["env"] == configs[1]["env"]
    result = {"analysis_sha256": sha(__file__), "runs": [str(root) for root in roots], "command_differences": differences,
              "environment_equal": True, "cache_evidence": cache, "stages": rows,
              "guard_states": [{"source_sha256": sha(root / "state.json"), "sampled_peak_bytes": read(root / "state.json")["sampled_peak_gpu_memory_bytes"]} for root in roots],
              "candidate_full_qualification": False, "reason": "No separate strict near-full dual-128K capacity run on018; observed performance does not justify default promotion.",
              "quality_scope": "Saved frozen-harness oracle results plus independently rebound strict accounting and cache evidence; no model/tool/oracle execution.",
              "acceptance_scope": "Whole request only, never reasoning-phase acceptance or speculation speedup.",
              "timing_limit": "One run each. Natural output paths differ in long pairs. First-emitting lane changes, and reasoning spans include scheduling stalls during other-request prefill. No isolated kernel or steady-state claim."}
    (HERE / "analysis.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"stage_controls": [row["stage_controls_pass"] for row in rows], "identity": [row["identity"] for row in rows], "command_differences": differences}))


if __name__ == "__main__":
    main()
