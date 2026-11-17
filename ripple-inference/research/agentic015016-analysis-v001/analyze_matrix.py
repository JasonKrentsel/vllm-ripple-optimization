"""Compact the frozen full-matrix report and separately bind replay evidence."""
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[2]


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def output_hashes(stage, group_id, lane):
    root = stage / group_id / ("request_" + str(lane))
    message = read(root / "response.json")["message"]
    return {"request_file": sha(root / "request.json"),
            "reasoning_utf8": hashlib.sha256((message.get("reasoning_content") or "").encode()).hexdigest(),
            "final_utf8": hashlib.sha256((message.get("content") or "").encode()).hexdigest()}


def main():
    source = HERE / "matrix-full015-016/report.json"
    report = read(source)
    rows = []
    for pair in report["comparisons"]:
        if pair["repeat_bucket"] != "." or not pair["qualified"]:
            continue
        sides = [next(stage for stage in run["stages"] if stage["repeat_bucket"] == "." and stage["stage"] == pair["stage"] and stage["output_cap"] == pair["output_cap"]) for run in report["runs"]]
        lane_hashes = [[output_hashes(Path(side["directory"]), side["group_id"], lane) for lane in range(side["concurrency"])] for side in sides]
        rows.append({"stage": pair["stage"], "qualified": True, "primary_phase": sides[0]["requests"][0]["primary_phase"],
            "aggregate_015": sides[0]["aggregate"], "aggregate_016": sides[1]["aggregate"],
            "aggregate_ratio": pair["qualified_aggregate_ratio_b_over_a"],
            "lane_ratios": pair["qualified_lane_ratios_b_over_a"], "natural_output_lengths": pair["natural_output_lengths"],
            "lane_primary_tps_015": [lane["primary_full"]["tokens_per_second"] for lane in sides[0]["requests"]],
            "lane_primary_tps_016": [lane["primary_full"]["tokens_per_second"] for lane in sides[1]["requests"]],
            "actual_request_bytes_equal": [a["request_file"] == b["request_file"] for a, b in zip(*lane_hashes)],
            "reasoning_bytes_equal": [a["reasoning_utf8"] == b["reasoning_utf8"] for a, b in zip(*lane_hashes)],
            "final_bytes_equal": [a["final_utf8"] == b["final_utf8"] for a, b in zip(*lane_hashes)], "hashes": lane_hashes})
    candidate = Path(report["runs"][1]["run"])
    replay_root = candidate / "replay128k-c2-001"
    replay = read(replay_root / "summary.json")
    reporter_path = WORKSPACE / "outputs/benchmark/matrix-report-v001/report_matrix.py"
    if sha(reporter_path) != "6c68263236da78bb6b74f83f7e5dec4e958ec9641e84c3cf18679ae3b3353ea3":
        raise ValueError("Reviewed report binder changed")
    spec = importlib.util.spec_from_file_location("reviewed_matrix_binder", reporter_path)
    binder = importlib.util.module_from_spec(spec); spec.loader.exec_module(binder)
    bindings = {name: binder.bind_strict(replay_root / ("strict-" + name + ".json"), replay_root / name / "matrix003-reasoning-128k-c2") for name in ("cold", "warm")}
    stages = {name: replay_root / name / "matrix003-reasoning-128k-c2" for name in ("cold", "warm")}
    hashes = {name: [output_hashes(stage, read(stage / "summary.json")["groups"][0]["id"], lane) for lane in (0, 1)] for name, stage in stages.items()}
    main_stage = next(stage for stage in report["runs"][1]["stages"] if stage["stage"] == "reasoning-128k-c2" and stage["repeat_bucket"] == ".")
    main_hashes = [output_hashes(Path(main_stage["directory"]), main_stage["group_id"], lane) for lane in (0, 1)]
    replay_evidence = {"helper_report_sha256": sha(replay_root / "summary.json"),
        "helper_reported_pass": replay.get("pass"), "reviewed_wrapper_identity": replay.get("wrapper_sha256") == "b0f71d0ffe20f41033c0a43c40f98ed52b820089ad1e5e60f7f0b43f5f856177",
        "strict_bindings": bindings, "cold": replay["cold"], "warm": replay["warm"], "cold_label": replay["cold_label"], "warm_label": replay["replay_label"],
        "cold_warm_request_bytes_equal": [a["request_file"] == b["request_file"] for a, b in zip(hashes["cold"], hashes["warm"])],
        "cold_warm_output_text_equal": [a["reasoning_utf8"] == b["reasoning_utf8"] and a["final_utf8"] == b["final_utf8"] for a, b in zip(hashes["cold"], hashes["warm"])],
        "original016_cold_repeat_all_bytes_equal": [a == b for a, b in zip(main_hashes, hashes["cold"])], "hashes": hashes,
        "warm_counter_deltas": replay["warm_counter_deltas"], "both_lanes_reported_cached": replay.get("both_lanes_reported_positive_cached_tokens"),
        "process_continuity": replay.get("process_continuity"), "post_return_counter_change_observed": replay.get("post_return_counter_change_observed")}
    output = {"source_report_sha256": sha(source), "analysis_sha256": sha(Path(__file__)), "matrix_pairs": rows, "replay": replay_evidence,
              "scope": "Eight main cold matrix comparisons plus separate cold/exact-replay evidence. No universal winner; natural trajectories and cache conditions are explicit."}
    (HERE / "FULL-MATRIX-015-016.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    lines = ["# Full cold matrix 015 versus 016", "", "All eight main comparisons pass the saved controls, quality, strict usage and sampled-memory gates. **FP8 draft 016 is not a universal speed winner.** All actual request-file bytes match by lane. The three c1 outputs are byte-identical; most c2 reasoning trajectories differ.", "",
             "| Stage |015 aggregate TPS|016 aggregate TPS|Change|Lane TPS change|Output completion tokens 015 → 016|", "|---|---:|---:|---:|---|---|"]
    for row in rows:
        lengths = "; ".join(f"{entry['a_completion_tokens']}→{entry['b_completion_tokens']}" for entry in row["natural_output_lengths"])
        lanes = "/".join(f"{100*(ratio-1):+.2f}%" for ratio in row["lane_ratios"])
        lines.append(f"|{row['stage']}|{row['aggregate_015']['aggregate_active_interval_tps']:.3f}|{row['aggregate_016']['aggregate_active_interval_tps']:.3f}|{100*(row['aggregate_ratio']-1):+.2f}%|{lanes}|{lengths}|")
    lines += ["", "Coding c2 regresses in aggregate despite faster observed lane rates. Its unequal natural output lengths change overlap and the remaining single-stream tail. The 32K and 128K reasoning aggregates also regress, with different output trajectories; 128K lane 1 itself slows. These are observed workload results, not isolated proof that FP8 draft kernels cause each difference. No repetitions-based uncertainty estimate is available. Memory remains a gate rather than a score.", "",
              "The historical general 4096-token cap remains in the full inventory. Nested replay rows are deliberately unmatched with main matrix stages: the generic matrix reporter cannot discover the replay helper's different strict/cache layout. Its unqualified flags on those nested rows mean missing adapter coverage, not failed runtime quality. The separate reviewed helper reports success, and both strict reports are independently rebound to current raw artifact hashes here.", "",
              "## Separate 128K cold → exact replay", "", "The repeated cold 016 pair reproduces the original 016 actual request and output-text bytes for both lanes. Cold repeat aggregate reasoning TPS is 84.202; exact replay is 143.950, but replay outputs change from 6563/2761 to 7024/4947 tokens. Therefore this is a cache-condition/workload observation rather than an isolated same-output decode speedup.", "",
              "Cold repeat first-output times are 73.047/35.766 seconds; replay is 0.611/0.615 seconds. Replay reasoning interior rates are 84.575/79.936 TPS. Aggregate device-prefix hits increase 228864 for 229087 queried tokens. Both per-lane cached-token counts remain unavailable; the group counter does not establish complete retention for each prefix. Both stages pass natural correctness, strict usage, c2 overlap and sampled memory. The cold/replay labels stay distinct; no cache-label mismatch was hidden to obtain a ratio.", "",
              "All speculative acceptance counters remain whole-request only. Exact prompt/output hashes, lengths, strict bindings and all labeled replay counter deltas are retained in the companion JSON. No model reasoning text is reproduced."]
    (HERE / "FULL-MATRIX-015-016.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"qualified_main_pairs": len(rows), "all_requests_byte_equal": all(all(row["actual_request_bytes_equal"]) for row in rows),
                      "replay_strict_bindings": {name: evidence["pass"] for name, evidence in bindings.items()}, "original_cold_repeat_exact": replay_evidence["original016_cold_repeat_all_bytes_equal"]}))


if __name__ == "__main__":
    main()
