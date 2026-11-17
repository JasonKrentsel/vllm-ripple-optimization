"""Supplemental evaluator-vNext qualification of archived coding speed stages.

Keeps every original gate. Reuses pinned accounting/cache/overlap readers and
replaces only the independently replayed final-code semantic criterion.
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "evaluator-while-v001"))
from revalidate import HERE, NEW_SHA, OLD_SHA, check_workers, dump, load, sha

ROOT = HERE.parents[1]


def module(path, name, expected):
    if sha(path) != expected:
        raise ValueError("Pinned analysis source differs: " + str(path))
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def qualify(stage, validation, cache_helper, server_inputs=None):
    stage = Path(stage).resolve()
    archive = stage.parent
    check_workers()
    replayed = load(validation)
    if (replayed["old_worker_sha256"] != OLD_SHA or replayed["new_worker_sha256"] != NEW_SHA
            or replayed["reader_sha256"] != sha(HERE / "revalidate.py")):
        raise ValueError("Revalidation is not from the current pinned reader and workers")
    comparator = module(ROOT / "speed-compare-v002/compare_speed.py", "while_comparator",
                        "bfbdd583c0289e9e0f4c8822e975a74d61e137a1c8482e574a3dbe02073fd103")
    strict = module(ROOT / "bench-v3-r2/stream_speed.py", "while_strict",
                    "50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd")
    binder = module(ROOT / "matrix-report-v001/report_matrix.py", "while_cache_binder",
                    "6c68263236da78bb6b74f83f7e5dec4e958ec9641e84c3cf18679ae3b3353ea3")
    helper = module(Path(cache_helper).resolve(), "while_cache_helper",
                    "dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579")
    overlap = module(ROOT / "research/agentic015016-analysis-v001/overlap_analysis.py", "while_overlap",
                     "8cdaeec82bdfaa7c7cbabf615af0c00b8503cf338e10c95a842fc8e42bb8ba2f")
    telemetry = module(ROOT / "bench-v2/telemetry.py", "while_telemetry",
                       "03c55be5208ca70f1b1429ad1a03166a921a420ad4bd45e66b8ff8c636f8cce3")
    run = comparator.load_run(stage)
    errors = list(run["issues"])
    summary = run["summary"]
    if len(run["completed"]) != 1 or set(run["planned"]) != set(run["completed"]):
        raise ValueError("Expected exactly one complete prepared coding group")
    gid, group = next(iter(run["completed"].items()))
    if group["category"] != "coding" or group["concurrency"] not in (1, 2):
        raise ValueError("Only coding c1/c2 supported")
    if summary.get("forced_length") or summary.get("planned_groups") != 1 or summary.get("completed_groups") != 1:
        errors.append("Incomplete or forced-output stage")
    server_inputs = Path(server_inputs).resolve() if server_inputs else archive / "inputs-manifest.json"
    server_hash = sha(server_inputs)
    if run["server_manifest"]["sha256"] != server_hash:
        errors.append("Server input hash differs from recorded run")
    cache = binder.cache_evidence(stage, "vllm", server_hash, helper)
    saved_cache = load(archive / ("cache-control-" + stage.name) / "summary.json")
    cache_exit_only = (cache["errors"] == ["Cache controller/stage did not complete successfully"]
                       and saved_cache.get("stage_returncode") == 1 and saved_cache.get("pass") is False
                       and saved_cache.get("reset_confirmed") is True and saved_cache.get("stage_started") is True)
    cache_mechanics_ok = cache["pass"] is True or cache_exit_only
    # Stage-return1 remains recorded. It cannot excuse any raw reset/counter/source error.
    if not cache_mechanics_ok:
        errors.append("Cache mechanics did not independently pass")
    if cache.get("coverage") != "complete" or cache.get("process_start_continuity") != "passed":
        errors.append("Incomplete cache counter/process continuity evidence")
    sources = {str(stage / name): sha(stage / name) for name in ("summary.json", "prepared-cases.json", "manifest.json", "telemetry.jsonl")}
    samples = [json.loads(line) for line in (stage / "telemetry.jsonl").read_text().splitlines() if line]
    monitor = telemetry.Telemetry.__new__(telemetry.Telemetry)
    monitor.engine, monitor.samples = "vllm", samples
    recomputed_memory = monitor.summary()
    if recomputed_memory != summary["telemetry"]:
        errors.append("Raw telemetry summary differs from archived summary")
    memory = comparator.run_memory(run)
    if not memory["pass"] or not memory["sampled_peak_bytes"] < 70000000000:
        errors.append("Memory ceiling evidence failed")
    if recomputed_memory.get("no_observed_preemptions_or_retractions") is not True:
        errors.append("Zero interruption evidence unavailable")
    lanes = []
    for lane in range(group["concurrency"]):
        directory = stage / gid / ("request_" + str(lane))
        key = (directory / "generated_module.py").relative_to(archive.parent).as_posix()
        matches = [row for row in replayed["items"] if row["key"] == key]
        if len(matches) != 1:
            raise ValueError("No unique revalidated submission: " + key)
        semantic = matches[0]
        for relative, expected in semantic["identity"].items():
            if not expected or sha(archive.parent / relative) != expected:
                raise ValueError("Revalidated artifact bytes changed: " + relative)
        evidence = comparator.request_evidence(run, gid, lane, 1024)
        response = load(directory / "response.json")
        request = load(directory / "request.json")
        metric = response["metrics"]
        usage = metric.get("usage") or {}
        measured = strict.analyze_stream(directory / "stream.jsonl", usage.get("completion_tokens"), 512, request["max_tokens"])
        selected = measured["post_first_burst"]
        lane_errors = list(evidence["artifact_issues"]) + list(measured["counter_errors"])
        if measured.get("final_usage_reconciled") is not True or metric.get("completion_tokens") != usage.get("completion_tokens"):
            lane_errors.append("Final usage reconciliation failed")
        if not strict.valid_rate(selected) or not selected.get("fixed_window_complete"):
            lane_errors.append("Primary speed interval incomplete")
        actual_rate, recorded_rate = selected.get("tokens_per_second"), evidence["primary_full"].get("tokens_per_second")
        if not (type(actual_rate) in (int, float) and type(recorded_rate) in (int, float)
                and math.isfinite(actual_rate) and math.isfinite(recorded_rate)
                and math.isclose(actual_rate, recorded_rate, rel_tol=1e-9)):
            lane_errors.append("Recomputed primary speed differs from saved rate")
        prompt, completion, cap = usage.get("prompt_tokens"), usage.get("completion_tokens"), request["max_tokens"]
        if not (type(prompt) is int and type(completion) is int and type(cap) is int and 0 <= completion <= cap and prompt + cap <= 131072):
            lane_errors.append("Actual context window/cap failed")
        if not (metric.get("finish_reason") == "stop" and metric.get("saw_done") is True and not metric.get("error")):
            lane_errors.append("Natural stream completion failed")
        if not (semantic.get("status") == "evaluated" and semantic.get("case_count") == 80 and semantic.get("new_semantic_gate") is True):
            lane_errors.append("Versioned 80-case semantic check did not pass")
        evidence.pop("payload", None)
        evidence["primary_full"] = selected
        evidence.update(evaluator_vnext_qualified=not lane_errors, evaluator_vnext_errors=lane_errors,
                        semantic_revalidation_key=key, original_saved_quality=semantic["original_saved_gate"],
                        versioned_semantic_pass=semantic.get("new_semantic_gate"),
                        secondary_reasoning=measured["reasoning_inner"],
                        raw_sha256={name: sha(directory / name) for name in ("request.json", "response.json", "stream.jsonl")})
        lanes.append(evidence)
    aggregate = comparator.aggregate(lanes)
    if group["concurrency"] == 2 and (aggregate.get("all_request_phase_overlap_s") or 0) <= 0:
        errors.append("No simultaneous observed output intervals")
    if cache_exit_only and all(lane["quality"].get("pass") is True for lane in lanes):
        errors.append("Nonzero original stage exit not explained by a saved semantic failure")
    qualified = not errors and all(lane["evaluator_vnext_qualified"] for lane in lanes)
    return {"run": archive.name, "stage": stage.name, "server_inputs_path": str(server_inputs), "server_inputs_sha256": server_hash, "evaluator_version": "while-v001",
            "original_stage_eligible": group.get("speed_ranking_eligible"), "evaluator_vnext_qualified": qualified,
            "errors": errors, "requests": lanes, "aggregate": aggregate, "memory": memory,
            "raw_telemetry_recomputed": recomputed_memory, "cache_original_binding": cache,
            "cache_mechanics_independently_pass": cache_mechanics_ok, "original_cache_stage_returncode": saved_cache.get("stage_returncode"),
            "overlap": overlap.measure_pair(stage, strict) if group["concurrency"] == 2 and all(not lane["evaluator_vnext_errors"] for lane in lanes) else None,
            "source_sha256": sources, "revalidation_sha256": sha(validation), "analysis_sha256": sha(__file__),
            "scope": "Versioned supplemental qualification only. Original saved gates remain unchanged. No matched speedup until counterpart controls and the same evaluator are supplied. Request-wide acceptance is not phase acceptance."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--revalidation", required=True, type=Path)
    parser.add_argument("--cache-helper", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--server-inputs", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a new output path")
    result = qualify(args.stage, args.revalidation, args.cache_helper, args.server_inputs)
    dump(args.output, result)
    print(json.dumps({key: result[key] for key in ("run", "stage", "evaluator_vnext_qualified", "errors")}))


if __name__ == "__main__":
    main()
