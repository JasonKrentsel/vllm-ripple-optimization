"""Pinned offline pod-B comparison; explicit server manifests, unchanged raw data."""
import argparse
import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, data):
    Path(path).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def module(path, name, expected):
    if sha(path) != expected:
        raise ValueError("Source pin differs: " + str(path))
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def replay_cache(root, server_inputs, binder, helper, replay):
    folder = root / "replay128k-c2-001"
    saved = read(folder / "summary.json")
    assert saved["wrapper_sha256"] == sha(ROOT / "resume-analysis-v001/replay_long_pair.py")
    assert saved["pass"] is True and saved["exact_payload_identity_pass"] is True
    cold = binder.cache_evidence(folder / "cold/matrix003-reasoning-128k-c2", "vllm", sha(server_inputs), helper)
    assert cold["pass"], cold
    snapshots = []
    for name in ("before-replay", "after-replay", "after-replay-settled"):
        parsed = helper.parse_metrics((folder / "warm-cache-evidence" / (name + ".prom")).read_text(), "vllm")
        helper.require_idle(parsed, "vllm")
        snapshots.append((name, parsed))
    transitions = replay.checked_transitions(helper, snapshots)
    assert transitions == saved["warm_counter_transitions"]
    starts = [helper.selected_values(values, ("process_start_time_seconds",)) for _, values in snapshots]
    assert all(starts) and all(value == starts[0] for value in starts)
    changes = helper.compare_counters(snapshots[0][1], snapshots[-1][1], "vllm")
    assert changes == saved["warm_counter_deltas"]
    return {"pass": True, "cold": cold, "warm_transitions": transitions, "warm_counter_deltas": changes,
            "per_lane_cache_proof": saved["both_lanes_reported_positive_cached_tokens"],
            "source_sha256": sha(folder / "summary.json"), "conditions": [saved["cold_label"], saved["replay_label"]]}


def provenance(root, inputs):
    correction = read(root / "inputs-provenance-correction.json")
    original, corrected = read(root / "inputs-manifest.json"), read(inputs)
    assert correction["manifest_sha256"][inputs.name] == sha(inputs)
    assert correction["manifest_sha256"]["inputs-manifest.json"] == sha(root / "inputs-manifest.json")
    assert original["files"] == corrected["files"]
    starts = []
    for path in root.rglob("response.json"):
        value = read(path)
        if isinstance(value, dict) and isinstance(value.get("metrics"), dict):
            when = value["metrics"].get("wall_started_unix")
            if type(when) in (int, float):
                starts.append(when)
    assert starts and min(starts) > correction["recorded_unix"]
    return {"correction": correction, "correction_sha256": sha(root / "inputs-provenance-correction.json"),
            "exact_files_equal": True, "file_count": len(corrected["files"]),
            "earliest_saved_request_unix": min(starts), "all_saved_requests_after_correction": True,
            "metadata_difference_keys": [key for key in set(original) | set(corrected) if original.get(key) != corrected.get(key)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--control-inputs", required=True, type=Path)
    parser.add_argument("--candidate-inputs", required=True, type=Path)
    parser.add_argument("--cache-helper", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Fresh output directory required")
    args.output.mkdir()
    roots = [args.control.resolve(), args.candidate.resolve()]
    inputs = [args.control_inputs.resolve(), args.candidate_inputs.resolve()]
    comparator = module(ROOT / "speed-compare-v002/compare_speed.py", "bcomplete_comparator", "bfbdd583c0289e9e0f4c8822e975a74d61e137a1c8482e574a3dbe02073fd103")
    binder = module(ROOT / "matrix-report-v001/report_matrix.py", "bcomplete_binder", "6c68263236da78bb6b74f83f7e5dec4e958ec9641e84c3cf18679ae3b3353ea3")
    helper = module(args.cache_helper.resolve(), "bcomplete_helper", "dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579")
    strict = module(ROOT / "bench-v3-r2/stream_speed.py", "bcomplete_strict", "50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd")
    overlap = module(ROOT / "research/agentic015016-analysis-v001/overlap_analysis.py", "bcomplete_overlap", "8cdaeec82bdfaa7c7cbabf615af0c00b8503cf338e10c95a842fc8e42bb8ba2f")
    shared = module(ROOT / "research/018-chunk512-analysis-v001/analyze_018.py", "bcomplete_shared", "aeed165fda6b569035470b53a8e39d314f67b22c4862c5c95a4ce92165d61dcd")
    replay = module(ROOT / "resume-analysis-v001/replay_long_pair.py", "bcomplete_replay", "b0f71d0ffe20f41033c0a43c40f98ed52b820089ad1e5e60f7f0b43f5f856177")
    capacity = module(ROOT / "bench-v3-r2/capacity_evidence.py", "bcomplete_capacity", "f021bf2f86065029369f521d57d1ec4fa16efeebc205ca46a8e79b19fb20a87f")
    from qualify_coding_inputs import qualify
    proven = provenance(roots[0], inputs[0])
    caches = [replay_cache(root, path, binder, helper, replay) for root, path in zip(roots, inputs)]
    stages = [(name, "matrix003-" + name) for name in ("general-short-c1", "general-short-c2", "reasoning-short-c1", "coding-short-c1", "coding-short-c2")]
    stages += [(condition + "-128k-c2", "replay128k-c2-001/" + condition + "/matrix003-reasoning-128k-c2") for condition in ("cold", "warm")]
    rows = []
    for label, relative in stages:
        directories = [root / relative for root in roots]
        compared = comparator.compare(*directories, server_inputs_a=inputs[0], server_inputs_b=inputs[1], model_manifest=ROOT / "environment/models.lock.json")
        assert not compared["global_comparison_issues"] and len(compared["pairs"]) == 1
        pair = compared["pairs"][0]
        assert pair["comparison_status"] != "comparison_unavailable"
        assert all(not req["comparison_issues"] for req in pair["requests"])
        sides = []
        for index, (root, stage, server_inputs) in enumerate(zip(roots, directories, inputs)):
            original_binding = binder.find_strict(stage) if "128k" not in label else binder.bind_strict(root / "replay128k-c2-001" / ("strict-" + label.split("-")[0] + ".json"), stage)
            correction = None
            if label.startswith("coding"):
                correction = qualify(stage, HERE / "revalidation-all-003/revalidation.json", args.cache_helper, server_inputs)
                assert correction["evaluator_vnext_qualified"], correction["errors"]
                dump(args.output / (root.name + "-" + label + "-semantic.json"), correction)
                qualified = correction["evaluator_vnext_qualified"]
                cache = correction["cache_original_binding"]
            else:
                qualified = original_binding["pass"] is True
                cache = caches[index] if "128k" in label else binder.cache_evidence(stage, "vllm", sha(server_inputs), helper)
                qualified = qualified and cache["pass"] is True
            assert qualified
            group = read(stage / "summary.json")["groups"][0]
            requests, hashes, intervals = [], [], []
            for lane, request_pair in enumerate(pair["requests"]):
                request = request_pair[("a", "b")[index]]
                folder = stage / group["id"] / ("request_" + str(lane))
                response = read(folder / "response.json")
                metric = response["metrics"]
                intervals.append((metric["wall_started_unix"], metric["wall_finished_unix"]))
                requests.append({key: request[key] for key in ("completion_tokens", "prompt_tokens", "finish_reason", "quality", "primary_full", "primary_first512", "speculation")})
                requests[-1].update(lane=lane, ttft_s=metric["first_output_delta_s"], response_s=metric["response_s"],
                                    secondary_reasoning=strict.analyze_stream(folder / "stream.jsonl", metric["usage"]["completion_tokens"], 512, read(folder / "request.json")["max_tokens"])["reasoning_inner"])
                hashes.append({"request": sha(folder / "request.json"), "response": sha(folder / "response.json"), "stream": sha(folder / "stream.jsonl"),
                               "reasoning": shared.text_hash(response["message"].get("reasoning_content")), "final": shared.text_hash(response["message"].get("content"))})
                request.pop("payload", None)  # Exact payload hash and raw file remain; avoid duplicating 128K prompts.
            sides.append({"run": root.name, "qualified": qualified, "original_strict": original_binding,
                          "semantic_version": "while-v001" if correction else "frozen-original", "cache": cache,
                          "requests": requests, "hashes": hashes,
                          "overlap": overlap.measure_pair(stage, strict) if group["concurrency"] == 2 else None,
                          "operating_state": shared.operating_samples(root, intervals)})
        identities = [{"actual_request_bytes_equal": a["request"] == b["request"], "reasoning_bytes_equal": a["reasoning"] == b["reasoning"], "final_bytes_equal": a["final"] == b["final"]} for a, b in zip(sides[0]["hashes"], sides[1]["hashes"])]
        assert all(row["actual_request_bytes_equal"] for row in identities)
        ratio = pair["observed_aggregate_phase_ratio_b_over_a"]
        dump(args.output / (label + "-original-comparison.json"), compared)
        rows.append({"stage": label, "qualified_under_reported_evaluator": True, "original_comparator_status": pair["comparison_status"],
                     "ratio_width15_over_width7": ratio, "aggregate": pair["phase_aggregate"], "identity": identities, "sides": sides})
    feasibility = []
    for root in roots:
        folder = root / "capacity"
        evidence = capacity.audit(read(folder / "summary.json"), [json.loads(line) for line in (folder / "telemetry.jsonl").read_text().splitlines() if line])
        assert evidence == read(folder / "capacity-evidence.json") and evidence["strict_sampled_overlap_gate_pass"]
        smoke, state = read(root / "smoke/summary.json"), read(root / "state.json")
        assert smoke["pass"] is True and len(smoke["checks"]) == 4 and all(check["pass"] for check in smoke["checks"])
        assert state["exit_code"] == 0 and state["sampled_peak_gpu_memory_bytes"] < 70000000000
        feasibility.append({"run": root.name, "capacity": evidence, "features_pass_count": 4, "final_guard_peak_bytes": state["sampled_peak_gpu_memory_bytes"],
                            "state_sha256": sha(root / "state.json")})
    configs = [read(root / "config.json") for root in roots]
    assert configs[0]["env"] == configs[1]["env"]
    commands = [config["command"] for config in configs]
    command_changes = [{"operation": op, "width7": commands[0][i:j], "width15": commands[1][k:l]} for op, i, j, k, l in difflib.SequenceMatcher(a=commands[0], b=commands[1]).get_opcodes() if op != "equal"]
    gpu = [read(root / "pod-b-checks-001/summary.json")["gpu_uuid"] for root in roots]
    assert gpu[0] == gpu[1]
    result = {"analysis_sha256": sha(__file__), "roots": list(map(str, roots)), "server_inputs": [{"path": str(path), "sha256": sha(path)} for path in inputs],
              "same_gpu_uuid": gpu[0], "command_changes": command_changes, "environment_equal": True,
              "control_provenance": proven, "stages": rows, "feasibility": feasibility, "replay_cache": caches,
              "automatic_promotion": False, "heldout_complete": False,
              "scope": "Same-pod deployable width plus graph-coverage comparison; natural paths can differ. Original coding gates remain false and corrected coding gates are explicitly versioned. Full-request speculation only, no phase attribution. No universal or cross-machine speed claim."}
    dump(args.output / "analysis.json", result)
    print(json.dumps({"stages": [{"stage": row["stage"], "ratio": row["ratio_width15_over_width7"], "identity": row["identity"]} for row in rows]}))


if __name__ == "__main__":
    main()
