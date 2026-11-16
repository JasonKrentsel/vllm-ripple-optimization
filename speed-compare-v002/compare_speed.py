"""Compare two saved speed-bench runs, retaining failures and missing cases.

This is offline analysis only. No endpoint calls, tokenizer loads, or GPU work.
Ratios are B/A; higher means more observed output tokens per second on B.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

from reasoning_windows import analyze


MEASUREMENT_FILES = {"run_speed.py", "stream_speed.py", "workloads.py", "ripple_bench.py",
                     "engine_metrics.py", "telemetry.py", "long_context.py", "tool_worker.py"}
TOKENIZER_FILES = {"tokenizer.json", "tokenizer_config.json", "chat_template.jinja"}
REQUIRED_TOKENIZER_FILES = {"tokenizer.json", "tokenizer_config.json"}
ALLOWED_PAYLOAD_DIFFERENCES = {"return_spec_tokens_details"}
TARGET_REPO = "RedHatAI/Ripple-65B-Preview-NVFP4"
TARGET_REVISION = "b23d6f294102d2266a77f166bd0a35574579810b"


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def read_json(path, issues, required=True):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        if required:
            issues.append(f"{path.name}: {type(error).__name__}: {error}")
        return None


def selected_hashes(manifest, filenames):
    values, errors = {}, []
    for path, digest in (manifest.get("input_sha256") or {}).items():
        name = path.replace("\\", "/").rsplit("/", 1)[-1]
        if name not in filenames:
            continue
        if name in values and values[name] != digest:
            errors.append("Conflicting recorded hashes for " + name)
        values[name] = digest
    return values, errors


def load_run(directory):
    path, issues = Path(directory).resolve(), []
    manifest = read_json(path / "manifest.json", issues) or {}
    prepared = read_json(path / "prepared-cases.json", issues) or []
    summary = read_json(path / "summary.json", issues)
    if summary is None:
        partial = read_json(path / "partial-results.json", issues, required=False) or []
        summary = {"groups": partial, "memory_gate_pass": False, "incomplete_run": True}
    planned, completed = {}, {}
    for label, groups, destination in (("prepared", prepared, planned), ("completed", summary.get("groups", []), completed)):
        for group in groups:
            if group["id"] in destination:
                issues.append(f"Duplicate {label} group id: {group['id']}")
            destination[group["id"]] = group
    tokenizer, errors = selected_hashes(manifest, TOKENIZER_FILES)
    issues.extend(errors)
    measurement, errors = selected_hashes(manifest, MEASUREMENT_FILES)
    issues.extend(errors)
    oracle, errors = selected_hashes(manifest, {"oracle.py"})
    issues.extend(errors)
    for kind, actual, required in (("tokenizer", tokenizer, REQUIRED_TOKENIZER_FILES), ("measurement", measurement, MEASUREMENT_FILES)):
        missing = required - set(actual)
        if missing:
            issues.append(f"Missing {kind} hashes: {', '.join(sorted(missing))}")
    args = manifest.get("args") or {}
    server_path = args.get("server_manifest")
    server = {"path_recorded": server_path, "sha256": (manifest.get("input_sha256") or {}).get(server_path)}
    return {"path": path, "manifest": manifest, "summary": summary, "planned": planned, "completed": completed,
            "issues": issues, "tokenizer_hashes": tokenizer, "measurement_hashes": measurement,
            "oracle_hashes": oracle, "server_manifest": server}


def differences(first, second):
    return {key: {"a": first.get(key), "b": second.get(key)}
            for key in sorted(set(first) | set(second)) if first.get(key) != second.get(key)}


def verify_alias_identity(first, second, server_inputs_a=None, server_inputs_b=None, model_manifest=None):
    """Verify a local metadata hash chain before treating served names as aliases.

    Does not read weight shards or assert that a live process loaded these bytes.
    """
    supplied = [server_inputs_a, server_inputs_b, model_manifest]
    proof = {"supplied": any(supplied), "passed": False, "issues": [], "servers": {},
             "required_target": {"repo": TARGET_REPO, "revision": TARGET_REVISION},
             "scope": "Recorded metadata identity only. Local supplied server-input files must hash to each run's manifest; their identical models.lock.json hash must match the supplied common model manifest. No network, live-server query, or weight-shard rehash is performed."}
    if not any(supplied):
        return proof
    if not all(supplied):
        proof["issues"].append("Alias identity proof requires server-inputs A, server-inputs B and common model manifest")
        return proof
    hashes = []
    for side, run, path in (("a", first, server_inputs_a), ("b", second, server_inputs_b)):
        path = Path(path).resolve()
        errors = []
        data = read_json(path, errors)
        proof["issues"].extend(side.upper() + ": " + error for error in errors)
        if data is None:
            continue
        local_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        expected = run["server_manifest"].get("sha256")
        entry = {"local_path": str(path), "actual_sha256": local_hash,
                 "run_recorded_path": run["server_manifest"].get("path_recorded"), "run_recorded_sha256": expected}
        proof["servers"][side] = entry
        if not expected or local_hash != expected:
            proof["issues"].append(side.upper() + ": supplied server-input bytes do not match recorded server_manifest SHA256")
        if not isinstance(data, dict) or not isinstance(data.get("files"), list):
            proof["issues"].append(side.upper() + ": server-input manifest does not contain a files list")
            continue
        model_entries = [item for item in data["files"] if isinstance(item, dict)
                         and str(item.get("path", "")).replace("\\", "/").rsplit("/", 1)[-1] == "models.lock.json"]
        found = {item.get("sha256") for item in model_entries}
        if len(found) != 1 or not model_entries or not isinstance(next(iter(found)), str):
            proof["issues"].append(side.upper() + ": models.lock.json hash is missing or ambiguous")
            continue
        locked_hash = next(iter(found))
        entry["models_lock_sha256"] = locked_hash
        hashes.append(locked_hash)
    model_path = Path(model_manifest).resolve()
    errors = []
    models = read_json(model_path, errors)
    proof["issues"].extend("Model manifest: " + error for error in errors)
    if models is not None:
        actual_hash = hashlib.sha256(model_path.read_bytes()).hexdigest()
        proof["common_model_manifest"] = {"local_path": str(model_path), "sha256": actual_hash}
        if len(hashes) != 2 or hashes[0] != hashes[1] or hashes[0] != actual_hash:
            proof["issues"].append("Both recorded models.lock.json hashes and the common model manifest SHA256 must be identical")
        targets = [item for item in models if isinstance(item, dict) and item.get("repo") == TARGET_REPO] if isinstance(models, list) else []
        if len(targets) != 1 or targets[0].get("revision") != TARGET_REVISION:
            proof["issues"].append("Common model manifest must contain exactly one agreed Red Hat target at its pinned revision")
        else:
            target = targets[0]
            proof["verified_target"] = {"repo": target["repo"], "revision": target["revision"]}
            files = target.get("files") or []
            if not isinstance(files, list) or not files:
                proof["issues"].append("Pinned target has no recorded file hashes")
            else:
                proof["verified_target"]["recorded_file_count"] = len(files)
                file_hashes = {item["path"]: item.get("sha256") for item in files if isinstance(item, dict) and "path" in item}
                for name in REQUIRED_TOKENIZER_FILES:
                    for side, run in (("A", first), ("B", second)):
                        if file_hashes.get(name) != run["tokenizer_hashes"].get(name):
                            proof["issues"].append(side + ": tokenizer hash differs from pinned target's file manifest: " + name)
    proof["passed"] = not proof["issues"]
    return proof


def raw_records(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def near(first, second):
    return type(first) in (int, float) and type(second) in (int, float) and math.isclose(first, second, rel_tol=1e-8, abs_tol=1e-9)


def run_memory(run):
    summary, args = run["summary"], run["manifest"].get("args") or {}
    telemetry = summary.get("telemetry") or {}
    limit = args.get("memory_limit_bytes")
    peak = telemetry.get("sampled_peak_gpu_memory_bytes")
    passed = bool(summary.get("memory_gate_pass") and telemetry.get("primary_memory_evidence_complete")
                  and telemetry.get("primary_memory_source") == "nvml_total_minus_free"
                  and type(peak) is int and type(limit) is int and peak <= limit <= 70000000000)
    return {"pass": passed, "recorded_memory_gate_pass": summary.get("memory_gate_pass"),
            "limit_bytes": limit, "sampled_peak_bytes": peak,
            "primary_source": telemetry.get("primary_memory_source"),
            "primary_evidence_complete": telemetry.get("primary_memory_evidence_complete"),
            "fallback_samples": telemetry.get("fallback_memory_samples"),
            "scope": "Entire recorded run; sampled NVML total-free. Memory is a qualification constraint, never a ranking score."}


def request_evidence(run, group_id, lane, window_tokens):
    issues = []
    planned = run["planned"].get(group_id)
    group = run["completed"].get(group_id)
    prepared = planned["requests"][lane] if planned and lane < len(planned["requests"]) else None
    result = next((request for request in (group or {}).get("requests", []) if request.get("lane") == lane), None)
    if prepared is None:
        issues.append("Request is missing from prepared cases")
    if result is None:
        issues.append("Request result missing; failed/unrun cases remain in comparison")
    directory = run["path"] / group_id / ("request_" + str(lane))
    payload = read_json(directory / "request.json", issues)
    result = result or read_json(directory / "speed-result.json", issues, required=False) or {}
    metric = result.get("metrics") or {}
    if payload and prepared:
        if payload.get("messages") != prepared.get("messages"):
            issues.append("Actual request messages differ from prepared messages")
        if payload.get("max_tokens") != prepared.get("max_tokens"):
            issues.append("Actual output cap differs from prepared output cap")
        if payload.get("temperature") != 0:
            issues.append("Expected explicit temperature0")
        if payload.get("stream") is not True or payload.get("stream_options") != {"include_usage": True, "continuous_usage_stats": True}:
            issues.append("Missing exact continuous cumulative-usage settings")
    windows = {"counter_errors": [], "full_interior": {"available": False},
               "first_fixed_window": {"available": False}, "windows": []}
    try:
        windows = analyze(raw_records(directory / "stream.jsonl"), metric.get("completion_tokens"), window_tokens, 512)
    except (OSError, ValueError, TypeError, KeyError) as error:
        issues.append(f"Raw stream unavailable or invalid: {type(error).__name__}: {error}")
    issues.extend(windows["counter_errors"])
    stored = ((result.get("speed") or {}).get("reasoning_inner") or {})
    if stored.get("available"):
        for key in ("observed_tokens", "duration_s", "tokens_per_second", "first_count", "last_count"):
            if not near(stored.get(key), windows["full_interior"].get(key)):
                issues.append("Offline reasoning interior disagrees with frozen metric: " + key)
        if stored.get("fixed_target_tokens") == 512 and stored.get("fixed_window_complete"):
            if not near(stored.get("fixed_window_tps"), windows["first_fixed_window"].get("tokens_per_second")):
                issues.append("Offline first512 window disagrees with frozen metric")
    if metric.get("usage") and metric.get("completion_tokens") != metric["usage"].get("completion_tokens"):
        issues.append("Summary completion count differs from usage")
    quality = result.get("quality") or {"status": "missing", "pass": False}
    category = (planned or group or {}).get("category")
    phase = "reasoning_inner" if category == "reasoning" else "post_first_burst"
    rate = windows["full_interior"] if category == "reasoning" else ((result.get("speed") or {}).get(phase) or {})
    fixed = windows["first_fixed_window"] if category == "reasoning" else {
        "available": rate.get("fixed_window_complete", False), "tokens_per_second": rate.get("fixed_window_tps"),
        "observed_tokens": rate.get("fixed_window_actual_tokens"), "duration_s": rate.get("fixed_window_s")}
    forced = bool((run["manifest"].get("args") or {}).get("force_length"))
    min_reasoning = (run["manifest"].get("args") or {}).get("min_reasoning_tokens", 1024)
    eligible = bool(not issues and quality.get("pass") and not forced and metric.get("finish_reason") == "stop"
                    and metric.get("saw_done") and not metric.get("error") and result.get("actual_token_window_pass")
                    and rate.get("available") and fixed.get("available")
                    and (category != "reasoning" or rate.get("observed_tokens", 0) >= min_reasoning))
    return {"artifact_issues": issues, "request_present": bool(result), "prepared_sha256": fingerprint(prepared) if prepared else None,
            "prepared_messages_sha256": fingerprint(prepared["messages"]) if prepared else None,
            "actual_payload_sha256": fingerprint(payload) if payload else None, "payload": payload,
            "task_definition_sha256": fingerprint(prepared["task"]) if prepared else None,
            "max_output_tokens": payload.get("max_tokens") if payload else None,
            "temperature": payload.get("temperature") if payload else None,
            "explicit_sampling_seed": payload.get("seed") if payload else None,
            "quality": quality, "finish_reason": metric.get("finish_reason"),
            "truncated": metric.get("finish_reason") == "length", "forced_length": forced,
            "completion_tokens": metric.get("completion_tokens"), "server_reasoning_tokens": result.get("server_reasoning_tokens"),
            "reasoning_characters": result.get("reasoning_character_count"),
            "retokenized_reasoning_tokens_estimate": metric.get("retokenized_reasoning_tokens"),
            "prompt_tokens": (metric.get("usage") or {}).get("prompt_tokens"),
            "local_prompt_tokens": result.get("local_prompt_tokens"),
            "server_prompt_matches_local": result.get("server_prompt_matches_local"),
            "primary_phase": phase, "primary_full": rate, "primary_first512": fixed,
            "eligible_before_memory_and_concurrency": eligible,
            "recorded_eligible_before_memory": result.get("speed_eligible_before_memory_gate"),
            "response_wall_output_tps": result.get("response_wall_output_tps"),
            "reasoning_windows": windows,
            "speculation": {"scope": "whole request only; never reasoning-phase acceptance", "active": metric.get("speculation_active"),
                            "normalized": metric.get("speculative_decoding"), "normalization": metric.get("speculative_decoding_normalization"),
                            "raw_server_metrics": metric.get("server_metrics"), "raw_sglext": metric.get("sglext_raw")},
            "_wall_started_unix": metric.get("wall_started_unix")}


def aggregate(requests):
    intervals = []
    for request in requests:
        phase, start = request["primary_full"], request.get("_wall_started_unix")
        if not phase.get("available") or type(start) not in (int, float):
            return {"available": False, "all_request_phase_overlap_s": None}
        intervals.append((start + phase["start_s"], start + phase["end_s"]))
    if not intervals:
        return {"available": False, "all_request_phase_overlap_s": None}
    end, union = None, 0.0
    for first, last in sorted(intervals):
        if end is None or first > end:
            union += last - first
            end = last
        elif last > end:
            union += last - end
            end = last
    envelope = max(last for _, last in intervals) - min(first for first, _ in intervals)
    overlap = max(0, min(last for _, last in intervals) - max(first for first, _ in intervals)) if len(intervals) > 1 else None
    count = sum(request["primary_full"]["observed_tokens"] for request in requests)
    return {"available": union > 0, "observed_tokens": count, "union_duration_s": union,
            "aggregate_active_interval_tps": count / union if union else None,
            "envelope_duration_s": envelope, "aggregate_envelope_tps": count / envelope if envelope else None,
            "all_request_phase_overlap_s": overlap,
            "overlap_note": "Overlap of client-observed phase intervals; does not independently prove simultaneous GPU kernel execution."}


def ratio(first, second):
    return second / first if type(first) in (int, float) and type(second) in (int, float) and first > 0 and math.isfinite(first) and math.isfinite(second) else None


def compare(left, right, window_tokens=1024, server_inputs_a=None, server_inputs_b=None, model_manifest=None):
    first, second = load_run(left), load_run(right)
    global_issues = ["A: " + issue for issue in first["issues"]] + ["B: " + issue for issue in second["issues"]]
    alias_proof = verify_alias_identity(first, second, server_inputs_a, server_inputs_b, model_manifest)
    global_issues.extend(alias_proof["issues"])
    for key in ("tokenizer_hashes", "measurement_hashes", "oracle_hashes"):
        if first[key] != second[key]:
            global_issues.append(key + " mismatch")
    first_args, second_args = first["manifest"].get("args") or {}, second["manifest"].get("args") or {}
    for key in ("force_length", "window_tokens", "min_reasoning_tokens", "cache_label", "memory_limit_bytes"):
        if first_args.get(key) != second_args.get(key):
            global_issues.append("Matched-run setting differs: " + key)
    memory = {"a": run_memory(first), "b": run_memory(second)}
    pairs, windows_rows = [], []
    group_ids = list(dict.fromkeys([*first["planned"], *second["planned"], *first["completed"], *second["completed"]]))
    for group_id in group_ids:
        planned_a, planned_b = first["planned"].get(group_id), second["planned"].get(group_id)
        meta = planned_a or planned_b or first["completed"].get(group_id) or second["completed"].get(group_id)
        group_issues = list(global_issues)
        if not planned_a or not planned_b:
            group_issues.append("Group absent from one prepared run")
        elif {key: planned_a.get(key) for key in ("category", "context", "concurrency", "repeat")} != {key: planned_b.get(key) for key in ("category", "context", "concurrency", "repeat")}:
            group_issues.append("Group category/context/concurrency/repeat mismatch")
        lanes = max([len(group.get("requests", [])) for group in (planned_a, planned_b, first["completed"].get(group_id), second["completed"].get(group_id)) if group] or [0])
        requests = []
        for lane in range(lanes):
            a, b = request_evidence(first, group_id, lane, window_tokens), request_evidence(second, group_id, lane, window_tokens)
            issues = list(group_issues) + ["A: " + issue for issue in a["artifact_issues"]] + ["B: " + issue for issue in b["artifact_issues"]]
            for key in ("prepared_messages_sha256", "task_definition_sha256", "max_output_tokens", "temperature"):
                if a[key] != b[key]:
                    issues.append(key + " mismatch")
            if meta.get("category") == "reasoning" and not first["oracle_hashes"]:
                issues.append("Reasoning oracle hash missing")
            model_a, model_b = (a["payload"] or {}).get("model"), (b["payload"] or {}).get("model")
            different_aliases = model_a != model_b
            alias_allowed = bool(different_aliases and isinstance(model_a, str) and model_a and isinstance(model_b, str) and model_b and alias_proof["passed"])
            ignored = ALLOWED_PAYLOAD_DIFFERENCES | ({"model"} if alias_allowed else set())
            pa = {key: value for key, value in (a["payload"] or {}).items() if key not in ignored}
            pb = {key: value for key, value in (b["payload"] or {}).items() if key not in ignored}
            payload_diff = differences(pa, pb)
            if payload_diff:
                issues.append("Actual request payload differs beyond allowed engine instrumentation")
            matched = not issues
            qualified = matched and a["eligible_before_memory_and_concurrency"] and b["eligible_before_memory_and_concurrency"] and memory["a"]["pass"] and memory["b"]["pass"]
            full_ratio = ratio(a["primary_full"].get("tokens_per_second"), b["primary_full"].get("tokens_per_second")) if matched else None
            fixed_ratio = ratio(a["primary_first512"].get("tokens_per_second"), b["primary_first512"].get("tokens_per_second")) if matched else None
            completion_a, completion_b = a["completion_tokens"], b["completion_tokens"]
            length_delta = completion_b - completion_a if type(completion_a) is int and type(completion_b) is int else None
            pair = {"lane": lane, "comparison_status": "comparison_unavailable" if not matched else "qualified" if qualified else "matched_not_qualified",
                    "comparison_issues": list(dict.fromkeys(issues)), "payload_difference_keys": list(payload_diff),
                    "served_model_aliases": {"a": model_a, "b": model_b, "different": different_aliases,
                                             "difference_allowed_by_verified_model_hash_chain": alias_allowed},
                    "a": a, "b": b, "observed_full_phase_ratio_b_over_a": full_ratio,
                    "observed_first512_ratio_b_over_a": fixed_ratio,
                    "qualified_full_phase_ratio_b_over_a": full_ratio if qualified else None,
                    "qualified_first512_ratio_b_over_a": fixed_ratio if qualified else None,
                    "natural_output_length": {"a_completion_tokens": completion_a, "b_completion_tokens": completion_b,
                                              "delta_b_minus_a": length_delta, "ratio_b_over_a": ratio(completion_a, completion_b),
                                              "different": completion_a != completion_b if completion_a is not None and completion_b is not None else None,
                                              "note": "Natural output length/content can differ across stacks despite identical inputs. Full-interval rates cover different trajectories; first512 windows reduce length bias but do not equate generated content."}}
            for label, evidence in (("a", a), ("b", b)):
                for window in evidence["reasoning_windows"]["windows"]:
                    windows_rows.append({"side": label, "group_id": group_id, "lane": lane, **window})
            requests.append(pair)
        aggregates = {side: aggregate([request[side] for request in requests]) for side in ("a", "b")}
        c2_ok = {side: meta.get("concurrency") == 1 or (aggregates[side].get("all_request_phase_overlap_s") or 0) > 0 for side in ("a", "b")}
        group_matched = bool(requests) and all(request["comparison_status"] != "comparison_unavailable" for request in requests)
        group_qualified = group_matched and all(request["comparison_status"] == "qualified" for request in requests) and all(c2_ok.values())
        if not all(c2_ok.values()):
            for request in requests:
                if request["comparison_status"] == "qualified":
                    request["comparison_status"] = "matched_not_qualified"
                    request["qualified_full_phase_ratio_b_over_a"] = request["qualified_first512_ratio_b_over_a"] = None
        aggregate_ratio = ratio(aggregates["a"].get("aggregate_active_interval_tps"), aggregates["b"].get("aggregate_active_interval_tps")) if group_matched else None
        pairs.append({"id": group_id, **{key: meta.get(key) for key in ("category", "context", "concurrency", "repeat")},
                      "comparison_status": "comparison_unavailable" if not group_matched else "qualified" if group_qualified else "matched_not_qualified",
                      "requests": requests, "phase_aggregate": aggregates, "phase_overlap_gate": c2_ok,
                      "observed_aggregate_phase_ratio_b_over_a": aggregate_ratio,
                      "qualified_aggregate_phase_ratio_b_over_a": aggregate_ratio if group_qualified else None})
    def describe(run):
        return {"directory": str(run["path"]), "engine": (run["manifest"].get("args") or {}).get("engine"),
                "server_manifest": run["server_manifest"], "tokenizer_hashes": run["tokenizer_hashes"],
                "measurement_hashes": run["measurement_hashes"], "oracle_hashes": run["oracle_hashes"],
                "planned_groups": len(run["planned"]), "completed_groups": len(run["completed"])}
    return {"schema_version": 2, "a": describe(first), "b": describe(second), "global_comparison_issues": global_issues,
            "model_alias_identity_proof": alias_proof,
            "run_argument_differences": differences(first_args, second_args), "memory": memory,
            "pairs": pairs, "window_rows": windows_rows,
            "all_pairs_qualified": bool(pairs) and all(pair["comparison_status"] == "qualified" for pair in pairs),
            "notes": ["B/A output-rate ratios; memory is a separate hard gate. Failed, missing, truncated and unmatched cases are retained.",
                      "Engine/server configuration differences are allowed and reported. This is a deployable-stack comparison, not an isolated engine causal effect.",
                      "Server manifests are recorded by path/hash when provided; byte-identical model weights or server configuration cannot be inferred from tokenizer identity alone.",
                      "Speculation counters are whole-request only. SGLang nominal proposals and accepted-before-terminal-trim counts retain their original normalization metadata.",
                      "Matched_not_qualified ratios are diagnostic only. No aggregate winner or automatic server selection is inferred."]}


def render_markdown(result):
    def number(value):
        return "unavailable" if value is None else f"{value:.3f}"
    lines = ["# Saved output-speed comparison", "", f"A: `{result['a']['directory']}`", f"B: `{result['b']['directory']}`", "",
             "Ratios are B/A. Memory is a qualification constraint; failed and missing cases remain visible.", "",
             "| Case / lane | Status | Quality A / B | Tokens A / B | Full phase TPS A / B | First512 TPS A / B | Full ratio | First512 ratio |",
             "|---|---|---|---|---|---|---|---|"]
    for group in result["pairs"]:
        for pair in group["requests"]:
            a, b = pair["a"], pair["b"]
            lines.append(f"| {group['id']} / {pair['lane']} | {pair['comparison_status']} | {a['quality'].get('status')} / {b['quality'].get('status')} | {a['completion_tokens']} / {b['completion_tokens']} | {number(a['primary_full'].get('tokens_per_second'))} / {number(b['primary_full'].get('tokens_per_second'))} | {number(a['primary_first512'].get('tokens_per_second'))} / {number(b['primary_first512'].get('tokens_per_second'))} | {number(pair['observed_full_phase_ratio_b_over_a'])} | {number(pair['observed_first512_ratio_b_over_a'])} |")
            if pair["comparison_issues"]:
                lines.extend(["", "Unavailable reasons: " + "; ".join(pair["comparison_issues"]), ""])
    lines += ["", "## Reasoning-window variation", "", "Nonoverlapping windows end on observed cumulative-token counters, without interpolation. Each window contains at least its target token count. Percentiles use nearest rank; the final incomplete tail is excluded.", "",
              "| Case / lane / side | Full windows | p10 / median / p90 TPS | Early / middle / late pooled TPS |",
              "|---|---|---|---|"]
    for group in result["pairs"]:
        for pair in group["requests"]:
            for side in ("a", "b"):
                windows = pair[side]["reasoning_windows"]
                summary, positions = windows.get("window_summary") or {}, windows.get("position_summaries") or {}
                lines.append(f"| {group['id']} / {pair['lane']} / {side.upper()} | {summary.get('window_count', 0)} | {' / '.join(number(summary.get(key)) for key in ('p10_tps', 'median_tps', 'p90_tps'))} | {' / '.join(number((positions.get(key) or {}).get('pooled_tps')) for key in ('early', 'middle', 'late'))} |")
    lines += ["", "Natural output-length differences are retained in JSON. Full-phase speed can change as an answer gets longer; first512 comparisons do not guarantee identical generated content. Whole-request draft acceptance is never presented as reasoning-only acceptance.", "", "## Memory and configuration", ""]
    for side in ("a", "b"):
        memory = result["memory"][side]
        lines.append(f"- {side.upper()}: memory gate `{memory['pass']}`, sampled peak `{memory['sampled_peak_bytes']}` bytes, source `{memory['primary_source']}`.")
    proof = result.get("model_alias_identity_proof") or {}
    lines += ["", f"Served-alias identity proof supplied: `{proof.get('supplied', False)}`; verified metadata hash chain passed: `{proof.get('passed', False)}`. This checks recorded metadata, without rehashing model weights or querying a live process."]
    for group in result["pairs"]:
        for pair in group["requests"]:
            aliases = pair.get("served_model_aliases") or {}
            if aliases.get("different"):
                lines.append(f"- {group['id']} / {pair['lane']}: alias A `{aliases['a']}`, B `{aliases['b']}`; permitted by verified common target manifest: `{aliases['difference_allowed_by_verified_model_hash_chain']}`.")
    lines += ["", "Exact request/hash checks, concurrency overlap, configuration argument differences, raw whole-request speculation counters, and qualification reasons are in comparison.json. Per-window transitions are in reasoning-windows.csv."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("a", help="Saved speed-bench run directory A")
    parser.add_argument("b", help="Saved speed-bench run directory B")
    parser.add_argument("--output", required=True, help="Fresh offline comparison output directory")
    parser.add_argument("--window-tokens", type=int, default=1024)
    parser.add_argument("--server-inputs-a", help="Local server inputs-manifest.json for A, with run-recorded SHA256")
    parser.add_argument("--server-inputs-b", help="Local server inputs-manifest.json for B, with run-recorded SHA256")
    parser.add_argument("--model-manifest", help="Common local models.lock.json; enables alias differences only after hash/revision validation")
    args = parser.parse_args()
    if args.window_tokens < 1:
        parser.error("Window tokens must be positive")
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        parser.error("Use a fresh empty output directory")
    if any((args.server_inputs_a, args.server_inputs_b, args.model_manifest)) and not all((args.server_inputs_a, args.server_inputs_b, args.model_manifest)):
        parser.error("Supply all three: --server-inputs-a, --server-inputs-b, --model-manifest")
    result = compare(args.a, args.b, args.window_tokens, args.server_inputs_a, args.server_inputs_b, args.model_manifest)
    result["offline_analysis_code_sha256"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in Path(__file__).parent.glob("*.py")}
    out.mkdir(parents=True, exist_ok=True)
    (out / "comparison.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "comparison.md").write_text(render_markdown(result), encoding="utf-8")
    fields = ["side", "group_id", "lane", "index", "position", "first_count", "last_count", "start_s", "end_s", "observed_tokens", "duration_s", "tokens_per_second", "target_tokens", "overshoot_tokens", "midpoint_fraction_of_interior_tokens"]
    with (out / "reasoning-windows.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(result["window_rows"])
    print(json.dumps({"output": str(out), "groups": len(result["pairs"]), "all_pairs_qualified": result["all_pairs_qualified"], "global_comparison_issues": result["global_comparison_issues"]}, indent=2))
    return 0 if result["all_pairs_qualified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
