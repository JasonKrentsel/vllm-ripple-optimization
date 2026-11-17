"""Read-only matrix inventory and gated reuse of frozen speed-compare-v002."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
WORKSPACE = Path(__file__).resolve().parents[3]
COMPARATOR_PINS = {"compare_speed.py": "bfbdd583c0289e9e0f4c8822e975a74d61e137a1c8482e574a3dbe02073fd103",
                   "reasoning_windows.py": "65a481d929727de517febe3c74660f0314729490fc469b1f8b593247f721d037"}
CACHE_PINS = {"84a59bd9f963a153339cbf80ebc470913ff3b8066f4a167eca6b7cea6803096d",
              "dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579"}
STRICT_PIN = "e818b511d3b7765f5561abe1c0655ec04c59044a963f5390f805e99c9e349bc3"
ANALYZER_PINS = {"stream_speed.py": "50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd",
                 "stream_speed_v1.py": "be671e9d2c2104ef93bfea5153e767887414ccde40f2dc2451920f2c14de3ce4"}
STAGE = re.compile(r"matrix(002|003)-((general|coding|reasoning)-(short|32k|128k)-c([12]))$")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_module(path, name):
    sys.path.insert(0, str(path.parent.resolve()))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def finite(value, positive=False):
    try:
        return type(value) in (int, float) and math.isfinite(value) and (value > 0 if positive else value >= 0)
    except OverflowError:
        return False


def json_safe(value):
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if type(value) is float and not math.isfinite(value):
        return {"invalid_nonfinite_value": repr(value)}
    return value


def valid_phase(request):
    phase = request["primary_full"]
    return (phase.get("available") is True and finite(request.get("_wall_started_unix"), True) and
            all(finite(phase.get(key), True) for key in ("duration_s", "tokens_per_second", "observed_tokens")) and
            finite(phase.get("start_s")) and finite(phase.get("end_s")) and phase["end_s"] > phase["start_s"] and
            math.isclose(phase["end_s"] - phase["start_s"], phase["duration_s"], rel_tol=1e-8) and
            math.isclose(phase["observed_tokens"] / phase["duration_s"], phase["tokens_per_second"], rel_tol=1e-8))


def require_dict(value, label):
    if not isinstance(value, dict):
        raise ValueError(label + " must be an object")
    return value


def require_list(value, label):
    if not isinstance(value, list):
        raise ValueError(label + " must be a list")
    return value


def _bind_strict(path, stage_dir):
    report = read(path)
    require_dict(report, "Strict report")
    errors = []
    if report.get("validator_sha256") != STRICT_PIN or report.get("reviewed_analyzer_hashes") != ANALYZER_PINS:
        errors.append("Strict validator/analyzer revision differs")
    bound = {}
    marker = "/" + stage_dir.name + "/"
    for recorded, expected in require_dict(report.get("raw_source_sha256"), "Strict source hashes").items():
        if not isinstance(recorded, str) or not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError("Strict source paths and hashes must be valid strings")
        pieces = recorded.replace("\\", "/").split(marker)
        if len(pieces) != 2:
            errors.append("Strict report contains an unrelated/ambiguous stage path")
            continue
        relative = Path(pieces[1])
        if relative.is_absolute() or ".." in relative.parts or str(relative) in bound:
            errors.append("Unsafe or duplicate strict source role")
            continue
        current = stage_dir / relative
        bound[str(relative)] = expected
        if not current.is_file() or sha(current) != expected:
            errors.append("Strict report source hash differs: " + str(relative))
    required = {"summary.json"}
    summary = require_dict(read(stage_dir / "summary.json"), "Stage summary")
    actual_groups = require_list(summary.get("groups"), "Stage groups")
    groups = require_list(report.get("groups"), "Strict groups")
    for group in actual_groups + groups:
        require_dict(group, "Group")
        if not isinstance(group.get("id"), str) or not group["id"]:
            raise ValueError("Group ID must be a nonempty string")
        for lane in require_list(group.get("requests"), "Group requests"):
            require_dict(lane, "Lane")
            if type(lane.get("lane")) is not int or lane["lane"] < 0:
                raise ValueError("Lane must be a nonnegative integer")
    actual_by_id = {group["id"]: group for group in actual_groups}
    expected_coverage = {(group["id"], lane["lane"]) for group in actual_groups for lane in group["requests"]}
    actual_coverage = [(group["id"], lane["lane"]) for group in groups for lane in group["requests"]]
    if not expected_coverage or set(actual_coverage) != expected_coverage or len(actual_coverage) != len(expected_coverage):
        errors.append("Strict report group/lane coverage differs from actual summary")
    if len(actual_by_id) != len(actual_groups) or len({group["id"] for group in groups}) != len(groups):
        errors.append("Duplicate group ID in summary/strict report")
    for group in groups:
        actual_group = actual_by_id.get(group["id"], {})
        expected_phase = "reasoning_inner" if actual_group.get("category") == "reasoning" else "post_first_burst"
        if group.get("strict_speed_ranking_eligible") is not True or group.get("original_speed_ranking_eligible") is not True:
            errors.append("Strict group is not literally eligible")
        for lane in group["requests"]:
            required |= {str(Path(group["id"]) / ("request_" + str(lane["lane"])) / filename)
                         for filename in ("request.json", "response.json", "stream.jsonl")}
            if (lane.get("strict_accounting_eligible") is not True or lane.get("final_usage_reconciled") is not True
                    or lane.get("errors") != [] or lane.get("phase") != expected_phase):
                errors.append("Strict lane eligibility, reconciliation, errors or phase contradicts pass")
            measured = require_dict(lane.get("measured_phase"), "Strict measured phase")
            actual_lane = next((item for item in actual_group.get("requests", []) if item["lane"] == lane["lane"]), {})
            rate, recorded = measured.get("tokens_per_second"), actual_lane.get("primary_phase_tps")
            if (measured.get("available") is not True or measured.get("fixed_window_complete") is not True
                    or not finite(rate, True) or not finite(recorded, True)
                    or not math.isclose(rate, recorded, rel_tol=1e-9)):
                errors.append("Strict measured phase unavailable or differs from current summary")
    if not required <= set(bound):
        errors.append("Strict report lacks required raw-source hashes")
    return {"path": str(path), "sha256": sha(path), "pass": report.get("pass") is True and not errors,
            "errors": errors, "groups": report.get("groups", [])}


def bind_strict(path, stage_dir):
    try:
        return _bind_strict(path, stage_dir)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError) as error:
        return {"path": str(path), "pass": False, "errors": [type(error).__name__ + ": " + str(error)], "groups": []}


def find_strict(stage_dir):
    matches = []
    summary = stage_dir / "summary.json"
    if not summary.is_file():
        return {"pass": False, "errors": ["Stage summary incomplete; strict report unavailable"]}
    marker = "/" + stage_dir.name + "/summary.json"
    for path in sorted(stage_dir.parent.glob("strict*.json")):
        try:
            report = require_dict(read(path), "Strict candidate")
            sources = require_dict(report.get("raw_source_sha256"), "Strict candidate source hashes")
            if any(isinstance(name, str) and name.replace("\\", "/").endswith(marker) for name in sources):
                matches.append(path)
        except (OSError, ValueError, TypeError, AttributeError):
            continue
    if len(matches) != 1:
        return {"pass": False, "errors": ["Strict report missing or ambiguous"], "candidates": list(map(str, matches))}
    return bind_strict(matches[0], stage_dir)


def cache_evidence(stage_dir, engine, server_hash, helper):
    folder = stage_dir.parent / ("cache-control-" + stage_dir.name)
    evidence = {"pass": False, "path": str(folder), "errors": [], "counter_deltas": [], "coverage": "unavailable"}
    try:
        report = require_dict(read(folder / "summary.json"), "Cache controller summary")
        reset = require_dict(read(folder / "reset-response.json"), "Reset response")
        evidence.update(wrapper_sha256=report.get("wrapper_sha256"), process_start_continuity=report.get("process_start_continuity"))
        if not (report.get("pass") is True and report.get("reset_confirmed") is True and report.get("stage_started") is True and report.get("stage_returncode") == 0):
            evidence["errors"].append("Cache controller/stage did not complete successfully")
        if report.get("wrapper_sha256") not in CACHE_PINS or report.get("engine") != engine or report.get("stage") != STAGE.fullmatch(stage_dir.name)[2]:
            evidence["errors"].append("Cache controller revision/engine/stage mismatch")
        if not server_hash or report.get("server_manifest_sha256") != server_hash:
            evidence["errors"].append("Cache server-manifest hash mismatch")
        if not helper.reset_succeeded(engine, reset):
            evidence["errors"].append("Raw reset response does not confirm success")
        for filename, expected in (("auth-inference-without-key.json", 401), ("auth-inference-with-key.json", 200)):
            if read(folder / filename).get("status") != expected:
                evidence["errors"].append("Recorded inference auth check failed")
        snapshots = {}
        for name in ("before-idle", "before-reset", "after-reset", "before-stage", "after-stage", "after-stage-settled"):
            snapshot = helper.parse_metrics((folder / (name + ".prom")).read_text(), engine)
            helper.require_idle(snapshot, engine)
            snapshots[name] = snapshot
        for a, b in (("before-idle", "before-reset"), ("after-reset", "before-stage"), ("before-reset", "before-stage")):
            if helper.selected_values(snapshots[a], helper.COUNTERS[engine]) != helper.selected_values(snapshots[b], helper.COUNTERS[engine]):
                evidence["errors"].append("Cache counter values/coverage changed before stage")
        changes = helper.compare_counters(snapshots["before-stage"], snapshots["after-stage-settled"], engine)
        evidence["counter_deltas"] = changes
        evidence["coverage"] = "complete" if all(row["coverage"] == "both" for row in changes) else "partial_labeled_series"
        if not changes or changes != report.get("stage_counter_deltas"):
            evidence["errors"].append("Cache counter evidence absent or differs from saved controller report")
        if any(row["coverage"] == "disappeared" or (row["delta"] is not None and row["delta"] < 0) for row in changes):
            evidence["errors"].append("Counter disappearance/decrease")
        starts = [helper.selected_values(value, ("process_start_time_seconds",)) for value in snapshots.values()]
        continuity = "passed" if all(starts) and all(value == starts[0] for value in starts) else "unavailable" if not any(starts) else "failed"
        if continuity == "failed" or continuity != report.get("process_start_continuity"):
            evidence["errors"].append("Process continuity evidence mismatch")
        evidence["source_sha256"] = {path.name: sha(path) for path in folder.iterdir() if path.is_file() and path.suffix in (".json", ".prom")}
        evidence["pass"] = not evidence["errors"]
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, AttributeError, OverflowError) as error:
        evidence["errors"].append(type(error).__name__ + ": " + str(error))
    return evidence


def inventory_stage(stage_dir, run_root, comparator, helper):
    match = STAGE.fullmatch(stage_dir.name)
    row = {"directory": str(stage_dir), "relative_directory": str(stage_dir.relative_to(run_root)), "plan_version": match[1],
           "stage": match[2], "category": match[3], "context": match[4], "concurrency": int(match[5]),
           "repeat_bucket": str(stage_dir.parent.relative_to(run_root)), "status": "incomplete", "qualified": False,
           "issues": [], "requests": [], "aggregate": {"available": False}, "memory": {}, "cache": {}, "strict": {}}
    try:
        run = comparator.load_run(stage_dir)
        row["issues"].extend(run["issues"])
        row["memory"] = comparator.run_memory(run)
        if not finite(row["memory"].get("sampled_peak_bytes")) or row["memory"].get("sampled_peak_bytes", 70000000000) >= 70000000000:
            row["memory"]["pass"] = False
        row["memory"]["strict_ceiling_bytes"] = 70000000000
        row["engine"] = run["manifest"].get("args", {}).get("engine")
        row["cache_label"] = run["manifest"].get("args", {}).get("cache_label")
        row["strict"] = find_strict(stage_dir)
        server_path = run_root / "inputs-manifest.json"
        server_hash = sha(server_path) if server_path.is_file() else None
        if run["server_manifest"].get("sha256") != server_hash:
            row["issues"].append("Benchmark server-manifest hash missing/mismatched")
        row["cache"] = cache_evidence(stage_dir, row["engine"], server_hash, helper)
        group_ids = list(dict.fromkeys([*run["planned"], *run["completed"]]))
        if len(group_ids) != 1:
            raise ValueError("One matrix stage must contain exactly one group")
        group_id = group_ids[0]
        row["group_id"] = group_id
        prepared, completed = run["planned"].get(group_id) or {}, run["completed"].get(group_id) or {}
        if any(prepared.get(key) != row[key] for key in ("category", "context", "concurrency")):
            row["issues"].append("Prepared metadata differs from stage path")
        lane_evidence = []
        for lane in range(row["concurrency"]):
            request = comparator.request_evidence(run, group_id, lane, 1024)
            lane_evidence.append(request)
            row["issues"] += [f"lane{lane}: " + error for error in request["artifact_issues"]]
            valid = valid_phase(request)
            fields = ("quality", "finish_reason", "truncated", "completion_tokens", "prompt_tokens", "max_output_tokens", "primary_phase", "primary_full", "primary_first512", "speculation")
            compact = {key: request.get(key) for key in fields}
            compact["speculation"] = {key: request["speculation"].get(key) for key in ("scope", "active", "normalized", "normalization")}
            compact.update(lane=lane, phase_numerically_valid=valid,
                           prepared_messages_sha256=request.get("prepared_messages_sha256"), task_definition_sha256=request.get("task_definition_sha256"))
            windows = request["reasoning_windows"]
            compact["secondary_reasoning"] = {"full_interior": windows["full_interior"], "first512": windows["first_fixed_window"],
                                              "counter_errors": windows["counter_errors"],
                                              "scope": "Secondary phase for general/code; never substitutes for category primary rate. Boundary bursts excluded."}
            response_path = stage_dir / group_id / ("request_" + str(lane)) / "response.json"
            if response_path.is_file():
                message = read(response_path).get("message", {})
                compact["output_text_sha256"] = comparator.fingerprint({key: message.get(key) for key in ("reasoning_content", "content")})
            row["requests"].append(compact)
        caps = {request["max_output_tokens"] for request in row["requests"]}
        row["output_cap"] = next(iter(caps)) if len(caps) == 1 else None
        if all(valid_phase(request) for request in lane_evidence):
            row["aggregate"] = comparator.aggregate(lane_evidence)
        row["quality_pass"] = bool(lane_evidence) and all(request["quality"].get("pass") is True for request in lane_evidence)
        row["overlap_pass"] = row["concurrency"] == 1 or finite(row["aggregate"].get("all_request_phase_overlap_s"), True)
        row["gates"] = {"input_and_artifact": not row["issues"], "quality": row["quality_pass"],
                        "memory": row["memory"].get("pass") is True, "cache": row["cache"].get("pass") is True,
                        "strict_stream": row["strict"].get("pass") is True, "overlap": row["overlap_pass"],
                        "original_speed": completed.get("speed_ranking_eligible") is True,
                        "request_eligibility": all(request["eligible_before_memory_and_concurrency"] for request in lane_evidence),
                        "finite_phase": all(valid_phase(request) for request in lane_evidence)}
        row["qualified"] = all(row["gates"].values())
        row["status"] = "qualified" if row["qualified"] else "unqualified" if (stage_dir / "summary.json").is_file() else "incomplete"
    except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError, OverflowError, AttributeError) as error:
        row["issues"].append(type(error).__name__ + ": " + str(error))
    return row


def key(row):
    return row["stage"], row.get("output_cap"), row.get("repeat_bucket", ".")


def inventory(run_root, comparator, helper, plan):
    existing = sorted(path for path in run_root.rglob("matrix00*-*") if path.is_dir() and STAGE.fullmatch(path.name))
    rows = [inventory_stage(path, run_root, comparator, helper) for path in existing]
    for group in plan["groups"]:
        expected = (group["stage"], group["per_request_output_cap"], ".")
        if not any(key(row) == expected for row in rows):
            rows.append({"stage": group["stage"], "category": group["category"], "context": group["context"],
                         "concurrency": group["concurrency"], "output_cap": group["per_request_output_cap"], "repeat_bucket": ".",
                         "status": "missing", "qualified": False, "requests": [], "issues": ["Planned cap/version has no matching saved stage"],
                         "plan_version": "planned003", "relative_directory": None, "aggregate": {}, "memory": {}, "cache": {}, "strict": {}})
    return {"run": str(run_root), "stages": rows, "all_recorded_and_planned_qualified": all(row["qualified"] for row in rows)}


def pair_reports(a, b, comparator, model_manifest):
    pairs = []
    for match_key in dict.fromkeys([*(key(row) for row in a["stages"]), *(key(row) for row in b["stages"])]):
        choices = [[row for row in run["stages"] if key(row) == match_key and row.get("directory")] for run in (a, b)]
        record = {"stage": match_key[0], "output_cap": match_key[1], "repeat_bucket": match_key[2], "qualified": False,
                  "qualified_aggregate_ratio_b_over_a": None, "qualified_lane_ratios_b_over_a": None, "issues": []}
        if any(len(rows) != 1 for rows in choices):
            record["issues"].append("Missing or ambiguous stage at this cap/repeat; no automatic selection")
            pairs.append(record)
            continue
        left, right = choices[0][0], choices[1][0]
        try:
            result = comparator.compare(left["directory"], right["directory"], 1024,
                                        str(Path(a["run"]) / "inputs-manifest.json"), str(Path(b["run"]) / "inputs-manifest.json"), model_manifest)
            record["issues"] += result["global_comparison_issues"]
            record["model_metadata_identity_pass"] = result["model_alias_identity_proof"]["passed"]
            record["base_comparator_statuses"] = [group["comparison_status"] for group in result["pairs"]]
            for group in result["pairs"]:
                record["issues"] += [issue for request in group["requests"] for issue in request["comparison_issues"]]
            record["qualified"] = left["qualified"] and right["qualified"] and result["all_pairs_qualified"] and not record["issues"]
            if len(result["pairs"]) == 1:
                group = result["pairs"][0]
                record["natural_output_lengths"] = [request["natural_output_length"] for request in group["requests"]]
                if record["qualified"]:
                    record["qualified_aggregate_ratio_b_over_a"] = group["qualified_aggregate_phase_ratio_b_over_a"]
                    record["qualified_lane_ratios_b_over_a"] = [request["qualified_full_phase_ratio_b_over_a"] for request in group["requests"]]
            record["all_gates_a"] = left.get("gates")
            record["all_gates_b"] = right.get("gates")
            record["identical_output_text_by_lane"] = [x.get("output_text_sha256") == y.get("output_text_sha256") if x.get("output_text_sha256") and y.get("output_text_sha256") else None for x, y in zip(left["requests"], right["requests"])]
        except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError, OverflowError, AttributeError) as error:
            record["issues"].append(type(error).__name__ + ": " + str(error))
        pairs.append(record)
    return pairs


def render(report):
    def number(value):
        return f"{value:.2f}" if finite(value) else "—"
    lines = ["# Saved matrix output-speed report", "", "Raw rates remain visible for failures; comparison ratios appear only after every gate passes. Memory is a constraint, not a score.", ""]
    for run in report["runs"]:
        lines += [f"Run: `{Path(run['run']).name}`", "", "| Stage / plan / cap | Status | Quality | Lane phase TPS | Aggregate active TPS | c2 overlap s | Peak GB | Failed gates |", "|---|---|---|---|---:|---:|---:|---|"]
        for row in run["stages"]:
            quality = "/".join(request["quality"].get("status", "missing") for request in row["requests"]) or "missing"
            rates = "/".join(number(request["primary_full"].get("tokens_per_second")) for request in row["requests"]) or "—"
            peak = row["memory"].get("sampled_peak_bytes")
            failed = ", ".join(name for name, passed in row.get("gates", {}).items() if not passed) or ("—" if row["qualified"] else "missing evidence")
            lines.append(f"| {row['stage']} / {row['plan_version']} / {row.get('output_cap')} | {row['status']} | {quality} | {rates} | {number(row['aggregate'].get('aggregate_active_interval_tps'))} | {number(row['aggregate'].get('all_request_phase_overlap_s'))} | {number(peak / 1e9 if finite(peak) else None)} | {failed} |")
        lines += ["", "Secondary reasoning-only phases (diagnostic unless the full request and every gate pass):", "", "| Stage / plan | Lane | Interior tokens | Interior seconds | Interior TPS | First512 TPS | First512 available |", "|---|---:|---:|---:|---:|---:|---|"]
        for row in run["stages"]:
            for request in row["requests"]:
                secondary = request["secondary_reasoning"]
                full, first = secondary["full_interior"], secondary["first512"]
                lines.append(f"| {row['stage']} / {row['plan_version']} | {request['lane']} | {full.get('observed_tokens', '—')} | {number(full.get('duration_s'))} | {number(full.get('tokens_per_second'))} | {number(first.get('tokens_per_second'))} | {first.get('available', False)} |")
        lines += ["", "Whole-request speculative counters and cache evidence:", "", "| Stage / plan | Lane | Accepted / proposed / rounds | Proposal meaning | Cache counter coverage | Cache hit deltas |", "|---|---:|---|---|---|---|"]
        for row in run["stages"]:
            hits = []
            for delta in row["cache"].get("counter_deltas", []):
                name, labels = json.loads(delta["series"])
                labels = dict(labels)
                if "hits_total" in name or name == "sglang:cached_tokens_total" or (name == "sglang:prefill_effective_tokens_total" and labels.get("mode", "").endswith("_hit")):
                    hits.append(f"{name.split(':')[-1]}{labels.get('mode', '')}={number(delta['delta'])}")
            for request in row["requests"]:
                spec = request["speculation"].get("normalized") or {}
                proposed = spec.get("num_draft_tokens")
                nominal = spec.get("num_draft_tokens_nominal")
                lines.append(f"| {row['stage']} / {row['plan_version']} | {request['lane']} | {spec.get('num_accepted_draft_tokens')} / {proposed if proposed is not None else nominal} / {spec.get('num_spec_steps')} | {'nominal width×rounds' if proposed is None and nominal is not None else 'server proposals' if proposed is not None else 'unavailable'} | {row['cache'].get('coverage', 'unavailable')} | {'; '.join(hits) or 'unavailable'} |")
        lines += [""]
    if report.get("comparisons") is not None:
        lines += ["| Paired stage / cap / repeat | Qualified | Aggregate B/A | Lane B/A |", "|---|---|---:|---|"]
        for pair in report["comparisons"]:
            lines.append(f"| {pair['stage']} / {pair['output_cap']} / {pair['repeat_bucket']} | {pair['qualified']} | {number(pair['qualified_aggregate_ratio_b_over_a'])} | {'/'.join(number(value) for value in pair['qualified_lane_ratios_b_over_a']) if pair['qualified_lane_ratios_b_over_a'] else '—'} |")
    lines += ["", "General/code use post-first-burst output TPS, including reasoning/final/tool output; reasoning uses the conservative reasoning interior. Aggregate is summed phase-token deltas divided by the union of active phase intervals. Acceptance is whole-request only. Sparse cache/process evidence does not independently exclude outside traffic. Exact gate errors, natural lengths, hashes and all labeled counters are retained in JSON. No configuration is automatically promoted."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="append", required=True, help="One or two local archived run roots")
    parser.add_argument("--output", required=True, help="Fresh report directory")
    parser.add_argument("--comparator-dir", default=str(WORKSPACE / "work/speed-compare-v002"))
    parser.add_argument("--cache-helper", default=str(WORKSPACE / "outputs/benchmark/cache-control-v001/run_cold_stage.py"))
    parser.add_argument("--plan", default=str(WORKSPACE / "outputs/benchmark/matrix-plan-003/matrix.json"))
    parser.add_argument("--model-manifest", help="Required to compare two runs")
    args = parser.parse_args()
    if len(args.run) not in (1, 2) or (len(args.run) == 2 and not args.model_manifest):
        parser.error("Use one or two run roots; two requires the common model manifest")
    out = Path(args.output)
    if out.exists():
        parser.error("Use a fresh output directory")
    comparator_dir, cache_path = Path(args.comparator_dir), Path(args.cache_helper)
    for name, expected in COMPARATOR_PINS.items():
        if sha(comparator_dir / name) != expected:
            raise ValueError("Frozen comparator hash differs: " + name)
    if sha(cache_path) not in CACHE_PINS:
        raise ValueError("Reviewed cache helper hash differs")
    comparator = load_module(comparator_dir / "compare_speed.py", "frozen_matrix_comparator")
    helper = load_module(cache_path, "frozen_cache_reader")
    roots = [Path(path).resolve() for path in args.run]
    if not all(root.is_dir() for root in roots):
        parser.error("Every archived run root must exist")
    plan = read(Path(args.plan))
    runs = [inventory(root, comparator, helper, plan) for root in roots]
    report = {"runs": runs, "comparisons": pair_reports(*runs, comparator, args.model_manifest) if len(runs) == 2 else None,
              "analysis_sha256": sha(Path(__file__)), "comparator_sha256": COMPARATOR_PINS, "cache_helper_sha256": sha(cache_path), "plan_sha256": sha(Path(args.plan)),
              "scope": "Offline evidence summary. No endpoint/GPU calls, raw-result edits, silent failure omission or pre-gate ranking."}
    out.mkdir(parents=True)
    (out / "report.json").write_text(json.dumps(json_safe(report), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(report), encoding="utf-8")
    print(json.dumps({"output": str(out), "stages_per_run": [len(run["stages"]) for run in runs], "qualified_per_run": [sum(row["qualified"] for row in run["stages"]) for run in runs]}))


if __name__ == "__main__":
    main()
