#!/usr/bin/env python3
"""Compare completed harness benchmarks; retain failures and metric coverage."""
import argparse
import hashlib
import json
from pathlib import Path
import posixpath
import re
import statistics


REQUIRED_CODE = {"ripple_bench.py", "agentic_speed.py", "stream_speed.py", "stream_speed_v1.py",
                 "fixtures.py", "tool_worker.py", "engine_metrics.py", "telemetry.py", "long_context.py"}
TOKENIZER_NAMES = {"tokenizer.json", "tokenizer_config.json", "chat_template.jinja"}


def normalized_path(path):
    return posixpath.normpath(str(path).replace("\\", "/"))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def input_identity(root, manifest, data):
    args, hashes, ignored_server, errors = manifest.get("args") or {}, {}, {}, []
    task_path = normalized_path(args["tasks_file"]) if args.get("tasks_file") else None
    server_paths = {normalized_path(args[key]) for key in ("server_manifest", "server_config", "launch_config") if args.get(key)}
    for path, value in (manifest.get("input_sha256") or {}).items():
        path = normalized_path(path)
        name = path.rsplit("/", 1)[-1]
        if path in server_paths:
            ignored_server[path] = value
            continue
        role = ("workload/tasks_file" if path == task_path else "measurement/" + name if name.endswith(".py")
                else "tokenizer/" + name if name in TOKENIZER_NAMES else "provenance/origin-manifest.json" if name == "origin-manifest.json"
                else "other/" + "/".join(path.split("/")[-2:]))
        if not isinstance(value, str) or not re.fullmatch("[0-9a-fA-F]{64}", value):
            errors.append("Invalid recorded SHA256 for " + role)
            continue
        value = value.lower()
        if role in hashes and hashes[role] != value:
            errors.append("Ambiguous content identity for " + role)
        hashes[role] = value
    for name in sorted(REQUIRED_CODE):
        if "measurement/" + name not in hashes:
            errors.append("Missing measurement hash: " + name)
    if task_path and "workload/tasks_file" not in hashes:
        errors.append("External tasks_file content hash missing")
    if args.get("tokenizer"):
        for name in ("tokenizer.json", "tokenizer_config.json"):
            if "tokenizer/" + name not in hashes:
                errors.append("Requested tokenizer hash missing: " + name)
    payload_hashes, payload_models = {}, {}
    for task in data["tasks"]:
        key = json.dumps([task["id"], task.get("repetition", 0), task["category"]], separators=(",", ":"))
        if key in payload_hashes:
            errors.append("Duplicate task/repetition/category key: " + key)
        directory = root / (task["id"] + "_r" + str(task.get("repetition", 0)))
        request_path = directory / "turn_00/request.json" if task["category"] == "coding" else directory / "request.json"
        try:
            payload = json.loads(request_path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict) or not isinstance(payload.get("messages"), list):
                raise ValueError("Initial payload/messages missing")
        except (OSError, ValueError, TypeError) as error:
            errors.append("Initial payload unavailable for " + key + ": " + type(error).__name__)
            payload_hashes[key] = None
            continue
        payload_models[key] = payload.get("model")
        effective = {field: value for field, value in payload.items() if field not in {"model", "return_spec_tokens_details"}}
        payload_hashes[key] = digest(effective)
    return {"hashes": hashes, "initial_payload_hashes": payload_hashes, "initial_served_model_names": payload_models,
            "errors": list(dict.fromkeys(errors)), "excluded_explicit_server_hashes": ignored_server,
            "definition": "Path-independent measurement/workload/tokenizer content and actual initial messages/tools/sampling. Later generated tool trajectories may differ. Served model aliases and engine stats-request flags are excluded and separately reported; server model/template/default equivalence remains external evidence."}


def summarize(path):
    root = Path(path)
    data = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if data.get("mode") != "bench":
        raise ValueError(str(root) + " is not a bench run")
    groups = {}
    for task in data["tasks"]:
        group = groups.setdefault(task["category"], {"total": 0, "success": 0, "durations": []})
        group["total"] += 1
        if task["pass"]:
            group["success"] += 1
            group["durations"].append(task["task_s"])
    for group in groups.values():
        durations = group.pop("durations")
        group["median_successful_task_s"] = statistics.median(durations) if durations else None
    requests = [m for t in data["tasks"] for m in t["turn_metrics"]]
    specs = [m["speculative_decoding"] for m in requests if isinstance(m.get("speculative_decoding"), dict)]
    fields = ["num_spec_steps", "num_draft_tokens", "num_verified_draft_tokens", "num_accepted_draft_tokens", "num_draft_tokens_nominal"]
    totals = {f: sum(s[f] for s in specs) if specs and all(isinstance(s.get(f), (int, float)) for s in specs) else None for f in fields}
    drafted, accepted, steps = totals["num_draft_tokens"], totals["num_accepted_draft_tokens"], totals["num_spec_steps"]
    totals.update(requests_with_metrics=len(specs), total_requests=len(requests),
                  draft_acceptance_rate=accepted / drafted if drafted and accepted is not None else None,
                  mean_acceptance_length=1 + accepted / steps if steps and accepted is not None else None,
                  zero_step_requests=sum(s.get("num_spec_steps") == 0 for s in specs))
    nominal = totals["num_draft_tokens_nominal"]
    totals["nominal_draft_acceptance_rate"] = accepted / nominal if nominal and accepted is not None else None
    totals["normalization_semantics"] = [dict(items) for items in sorted({tuple(sorted((k, str(v)) for k, v in m.get("speculative_decoding_normalization", {}).items() if k in ("engine", "proposal_denominator_kind", "accepted_semantics"))) for m in requests})]
    totals["comparison_note"] = "SGLang nominal proposals are configured width times rounds; actual proposed/verified remain unavailable. Accepted counts can precede terminal grammar trimming. Do not compare nominal SGLang rates to actual vLLM proposal rates as interchangeable metrics."
    result = {"run": str(root), "engine": data.get("engine", manifest["args"].get("engine", "vllm")), "label": data["label"], "success_count": data["success_count"],
              "task_count": data["task_count"], "success_rate": data["success_rate"],
              "successful_tasks_per_second": data["successful_tasks_per_second"],
              "aggregate_completion_tokens_per_second": data.get("aggregate_completion_tokens_per_second"),
              "sampled_peak_gpu_memory_bytes": data["telemetry"]["sampled_peak_gpu_memory_bytes"],
              "category_metrics": groups, "speculation": totals,
              "measured_output_speed": data.get("measured_output_speed"),
              "speed_note": "For v3 use measured_output_speed for output TPS and coverage/quality gates. Task latency speedup below is a supporting metric, not decode throughput.",
              "benchmark_configuration": {k: manifest["args"].get(k) for k in ["mode", "split", "categories", "repeats", "concurrency", "max_tokens", "max_turns", "temperature"]},
              "input_identity": input_identity(root, manifest, data),
              "recorded_server_settings": {k: manifest["args"].get(k) for k in ("engine", "model", "base_url", "server_manifest", "server_config", "launch_config")}}
    result["benchmark_configuration"]["task_source"] = "external_hashed_file" if manifest["args"].get("tasks_file") else "builtin_hashed_fixtures"
    result["benchmark_configuration"].update(harness_version=manifest.get("harness_version", 1), harness_sha256=manifest.get("harness_sha256"))
    return result, data


def compare(paths):
    runs = [summarize(p) for p in paths]
    base_summary, base_data = runs[0]
    base_tasks = {(t["id"], t["repetition"]): t for t in base_data["tasks"]}
    result = []
    for summary, data in runs:
        differences = {k: {"baseline": v, "candidate": summary["benchmark_configuration"].get(k)}
                       for k, v in base_summary["benchmark_configuration"].items()
                       if summary["benchmark_configuration"].get(k) != v}
        identity_differences = {}
        for field in ("hashes", "initial_payload_hashes"):
            baseline, candidate = base_summary["input_identity"][field], summary["input_identity"][field]
            changed = {key: {"baseline": baseline.get(key), "candidate": candidate.get(key)}
                       for key in sorted(set(baseline) | set(candidate)) if baseline.get(key) != candidate.get(key)}
            if changed:
                identity_differences[field] = changed
        identity_errors = base_summary["input_identity"]["errors"] + summary["input_identity"]["errors"]
        if identity_differences or identity_errors:
            differences["benchmark_input_identity"] = {"differences": identity_differences, "errors": sorted(set(identity_errors))}
        matched = []
        for task in data["tasks"]:
            base = base_tasks.get((task["id"], task["repetition"]))
            if base and base["pass"] and task["pass"] and type(task.get("task_s")) in (int, float) and task["task_s"] > 0:
                matched.append(base["task_s"] / task["task_s"])
        summary["configuration_differences_from_first"] = differences
        summary["input_identity_differences_from_first"] = identity_differences
        summary["comparison_status"] = "comparison_unavailable" if differences else "matched_benchmark_inputs"
        summary["server_setting_differences_from_first"] = {key: {"baseline": value, "candidate": summary["recorded_server_settings"].get(key)}
                                                            for key, value in base_summary["recorded_server_settings"].items()
                                                            if value != summary["recorded_server_settings"].get(key)}
        summary["paired_successful_tasks"] = len(matched)
        summary["median_paired_task_speedup_vs_first"] = statistics.median(matched) if matched and not differences else None
        summary["comparison_note"] = "Task-wall speedup uses successful pairs only and is suppressed on benchmark setting/content/initial-payload mismatch or missing evidence. Inspect failure counts. Server configuration differences are allowed and reported, not validated as equivalent; local tokenizer hashes do not establish server template/default identity."
        result.append(summary)
    return {"runs": result, "warning": "This table does not validate server equivalence. Compare pinned server/model/template/backend settings and cache conditions separately."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--output")
    args = parser.parse_args()
    result = compare(args.runs)
    text = json.dumps(result, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(text)
