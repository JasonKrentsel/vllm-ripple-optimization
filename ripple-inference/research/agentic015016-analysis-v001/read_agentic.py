"""Read saved agentic suites; reuse frozen accounting/comparison, no inference."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
PINS = {"compare_runs.py": "0ece5e77fc5a7b3c23c4ce2ed7159a17c9d41109db4826beb3e2d0d64a9b41c5",
        "agentic_speed.py": "ae1f26e821b2d9f6dc108e6a01def86817673dbcda8163488931c1e51b907f09",
        "stream_speed.py": "50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd",
        "stream_speed_v1.py": "be671e9d2c2104ef93bfea5153e767887414ccde40f2dc2451920f2c14de3ce4",
        "fixtures.py": "133c5d0e06718580f7a8b295a800665ca9990cc7b08f81982dd4c12afb86f041"}
CACHE_PIN = "dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def safe_json(value):
    if isinstance(value, dict):
        return {key: safe_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [safe_json(item) for item in value]
    if type(value) is float and not math.isfinite(value):
        return {"nonfinite_value": repr(value)}
    return value


def module(path, name):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def same(a, b):
    if type(a) is float and type(b) in (int, float):
        return math.isfinite(a) and math.isfinite(b) and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-8)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[key], b[key]) for key in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def history_step(previous_messages, response_message, executed):
    """Verify recorded executions correspond to calls, then rebuild next input."""
    calls = response_message.get("tool_calls", [])
    if len(calls) != len(executed):
        raise ValueError("Tool-call/execution count differs")
    messages = previous_messages + [response_message]
    for call, tool in zip(calls, executed):
        if call["function"]["name"] != tool["name"] or call["function"]["arguments"] != tool["arguments"]:
            raise ValueError("Actual tool call differs from recorded execution input")
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(tool["result"])})
    return messages


def file_trace(definition, tools, final_text):
    """Check saved read/write effects without executing generated code or tests."""
    content = definition["initial"]
    normalize = lambda value: value.replace("\r\n", "\n").replace("\r", "\n")
    for tool in tools:
        name, result = tool["name"], tool["result"]
        if name not in ("read_file", "write_file") or "error" in result:
            continue
        arguments = json.loads(tool["arguments"])
        if arguments.get("path") != definition["filename"]:
            raise ValueError("Successful tool accessed a different exercise file")
        if name == "read_file":
            if result != {"content": normalize(content)}:
                raise ValueError("Read-file result differs from hashed initial source/preceding writes")
        else:
            content = arguments["content"]
            if result != {"written": definition["filename"], "bytes": len(content.encode())}:
                raise ValueError("Write-file result contradicts actual tool input")
    if normalize(content) != final_text:
        raise ValueError("Final repository content differs from recorded successful writes")


def audit_task(stage, task, definition, args, strict, fixtures, hashes):
    directory = stage / (task["id"] + "_r" + str(task["repetition"]))
    issues, turns, messages = [], [], None
    recorded_task = read(directory / "task-result.json")
    if not same(recorded_task, {key: value for key, value in task.items() if key != "repetition"}):
        issues.append("Task-result artifact differs from suite task")
    if task["category"] == "coding":
        messages = [{"role": "system", "content": fixtures.CODE_SYSTEM}, {"role": "user", "content": definition["prompt"]}]
        spec = {"function": definition["function"], "cases": definition["cases"], "forbid_mutation": definition.get("forbid_mutation", False)}
        if read(directory / "test-spec.json") != spec:
            issues.append("Recorded code-test inputs differ from hashed workload")
        hashes[str(directory / "test-spec.json")] = sha(directory / "test-spec.json")
        repository_file = directory / "repository" / definition["filename"]
        file_trace(definition, task.get("tools_executed", []), repository_file.read_text(encoding="utf-8"))
        hashes[str(repository_file)] = sha(repository_file)
    else:
        messages = [{"role": "user", "content": definition["prompt"]}]
    for index, metric in enumerate(task["turn_metrics"]):
        turn_dir = directory / ("turn_%02d" % index) if task["category"] == "coding" else directory
        request, response = read(turn_dir / "request.json"), read(turn_dir / "response.json")
        for name in ("request.json", "response.json", "stream.jsonl"):
            hashes[str(turn_dir / name)] = sha(turn_dir / name)
        if request.get("messages") != messages:
            issues.append(f"turn{index}: actual input history differs from fixture/tool feedback")
        cap = args["max_tokens"] if task["category"] == "coding" else definition["max_tokens"]
        expected = {"model": args["model"], "messages": messages, "max_tokens": cap, "temperature": args["temperature"], "stream": True,
                    "stream_options": {"include_usage": True, "continuous_usage_stats": True}}
        if task["category"] == "coding":
            expected.update(tools=fixtures.TOOLS, tool_choice="auto")
        if args.get("engine") == "sglang":
            expected["return_spec_tokens_details"] = True
        if request != expected:
            issues.append(f"turn{index}: actual payload differs from fixed input/sampling/tool controls")
        if not same(response["metrics"], metric):
            issues.append(f"turn{index}: response metrics differ from task summary")
        count = (metric.get("usage") or {}).get("completion_tokens")
        checked = strict.analyze_stream(turn_dir / "stream.jsonl", count, 512, cap)
        if checked.get("counter_errors") or checked.get("final_usage_reconciled") is not True or not same(checked, metric.get("cumulative_output_speed")):
            issues.append(f"turn{index}: raw strict accounting differs or failed")
        executed = [entry for entry in task.get("tools_executed", []) if entry["turn"] == index]
        messages = history_step(messages, response["message"], executed)
        turns.append({"turn": index, "payload_sha256": digest(request), "completion_tokens": metric.get("completion_tokens"),
                      "finish_reason": metric.get("finish_reason"), "tool_inputs_sha256": digest([{key: tool[key] for key in ("name", "arguments", "result")} for tool in executed]),
                      "tool_names": [tool["name"] for tool in executed], "tool_count": len(executed),
                      "final_usage_reconciled": checked.get("final_usage_reconciled"), "counter_errors": checked.get("counter_errors")})
    if any(type(tool.get("turn")) is not int or not 0 <= tool["turn"] < len(turns) for tool in task.get("tools_executed", [])):
        issues.append("Recorded tool execution has invalid turn index")
    return {"id": task["id"], "category": task["category"], "pass": task["pass"], "issues": issues, "turns": turns,
            "fixture_sha256": digest(definition), "final_tests_pass": (task.get("final_tests") or {}).get("pass"),
            "task_result_sha256": sha(directory / "task-result.json")}


def cache_evidence(root, concurrency, helper):
    label = "agentic-tuning-c" + str(concurrency)
    before, after = root / ("prefix-reset-" + label), root / ("evidence-after-" + label)
    report, response = read(before / "summary.json"), read(before / "reset-response.json")
    files = [before / name for name in ("before-idle.prom", "before-reset.prom", "after-reset.prom")] + [after / "metrics.txt"]
    snapshots = [helper.parse_metrics(path.read_text(), "vllm") for path in files]
    for snapshot in snapshots:
        helper.require_idle(snapshot, "vllm")
    changes = [helper.compare_counters(a, b, "vllm") for a, b in zip(snapshots, snapshots[1:])]
    if any(row["coverage"] != "both" or row["delta"] < 0 for change in changes for row in change):
        raise ValueError("Cache counter continuity is incomplete/reset")
    if any(row["delta"] != 0 for change in changes[:2] for row in change):
        raise ValueError("Cache counters changed before suite")
    starts = [helper.selected_values(snapshot, ("process_start_time_seconds",)) for snapshot in snapshots]
    passed = (report.get("pass") is True and report.get("reset_confirmed") is True and report.get("helper_sha256") == CACHE_PIN
              and helper.reset_succeeded("vllm", response) and all(starts) and all(value == starts[0] for value in starts))
    return {"pass": passed, "helper_sha256": report.get("helper_sha256"), "driver_sha256": report.get("driver_sha256"),
            "suite_counter_deltas": changes[-1], "process_identity_continuous": all(starts) and all(value == starts[0] for value in starts),
            "scope": "One reset before the entire suite; later tool turns may reuse prefixes. Not a fresh cache for every turn.",
            "source_sha256": {str(path): sha(path) for path in files + [before / "summary.json", before / "reset-response.json"]}}


def inventory(root, concurrency, tasks_file, modules, helper):
    stage = root / ("matrix003-agentic-tuning-c" + str(concurrency))
    result = {"root": str(root), "stage": str(stage), "concurrency": concurrency, "status": "not_yet_archived", "issues": [], "categories": {}, "tasks": []}
    if not (stage / "summary.json").is_file():
        return result
    try:
        comparator, speed, strict, fixtures = modules
        compact, data = comparator.summarize(stage)
        manifest = read(stage / "manifest.json")
        result.update(status="archived", input_identity=compact["input_identity"], success_count=data["success_count"], task_count=data["task_count"],
                      suite_qualified=False, telemetry=data["telemetry"], label=data["label"], configuration=compact["benchmark_configuration"])
        result["issues"] += compact["input_identity"]["errors"]
        for name in comparator.REQUIRED_CODE:
            if compact["input_identity"]["hashes"].get("measurement/" + name) != sha(Path(comparator.__file__).parent / name):
                result["issues"].append("Recorded measurement/tool implementation differs: " + name)
        if compact["input_identity"]["hashes"].get("workload/tasks_file") != sha(tasks_file):
            raise ValueError("Supplied task-file bytes do not match benchmark manifest")
        definitions = {task["id"]: task for task in read(tasks_file)}
        args = manifest["args"]
        selected_categories = args["categories"].split(",") if args.get("categories") else None
        expected_keys = {(task["id"], repetition) for task in definitions.values()
                         if (args["split"] == "all" or task["split"] == args["split"])
                         and (not selected_categories or task["category"] in selected_categories)
                         for repetition in range(args["repeats"])}
        actual_keys = [(task["id"], task["repetition"]) for task in data["tasks"]]
        if set(actual_keys) != expected_keys or len(actual_keys) != len(expected_keys):
            result["issues"].append("Tasks missing, duplicated or added relative to selected fixed suite")
        if (data["task_count"] != len(data["tasks"]) or data["success_count"] != sum(task["pass"] is True for task in data["tasks"])
                or args["concurrency"] != concurrency or data["configured_concurrency"] != concurrency):
            result["issues"].append("Recorded task counts/concurrency contradict actual suite")
        hashes = {str(stage / name): sha(stage / name) for name in ("summary.json", "manifest.json", "output-speed.json")}
        result["tasks"] = [audit_task(stage, task, definitions[task["id"]], manifest["args"], strict, fixtures, hashes) for task in data["tasks"]]
        result["issues"] += [task["id"] + ": " + issue for task in result["tasks"] for issue in task["issues"]]
        if not same(read(stage / "output-speed.json"), data["measured_output_speed"]):
            result["issues"].append("Exported measured output-speed data differs from summary")
        mem = data["telemetry"]
        memory_pass = (data.get("sampled_memory_limit_pass") is True and mem.get("primary_memory_evidence_complete") is True
                       and mem.get("primary_memory_source") == "nvml_total_minus_free" and type(mem.get("sampled_peak_gpu_memory_bytes")) is int
                       and 0 < mem["sampled_peak_gpu_memory_bytes"] < 70000000000)
        recomputed = speed.benchmark_speed(data["tasks"], concurrency, memory_pass, data["wall_s"])
        if not same(recomputed, data["measured_output_speed"]):
            result["issues"].append("Frozen aggregation recomputation differs")
        result["cache"] = cache_evidence(root, concurrency, helper)
        if not result["cache"]["pass"]:
            result["issues"].append("Suite cache-control evidence did not pass")
        result.update(categories=data["measured_output_speed"]["categories"], all_tasks=data["measured_output_speed"]["all_tasks"],
                      source_sha256=hashes, memory_pass=memory_pass)
        result["controls_pass"] = not result["issues"] and memory_pass
        result["suite_qualified"] = result["controls_pass"] and data["measured_output_speed"]["all_tasks"]["primary_speed_ranking_eligible"] is True
        for category, category_result in result["categories"].items():
            category_result["offline_verified_category_qualified"] = result["controls_pass"] and category_result["primary_speed_ranking_eligible"] is True
        result["whole_request_speculation"] = {}
        for category in result["categories"]:
            metrics = [metric for task in data["tasks"] if task["category"] == category for metric in task["turn_metrics"]]
            counts = [metric.get("speculative_decoding") or {} for metric in metrics]
            fields = ("num_spec_steps", "num_draft_tokens", "num_verified_draft_tokens", "num_accepted_draft_tokens")
            result["whole_request_speculation"][category] = {field: sum(row[field] for row in counts) if counts and all(type(row.get(field)) is int for row in counts) else None for field in fields}
            result["whole_request_speculation"][category].update(turns=len(metrics), turns_with_counters=sum(bool(row) for row in counts), scope="Whole request, never a phase")
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RuntimeError) as error:
        result.update(status="incomplete_or_invalid", controls_pass=False)
        result["issues"].append(type(error).__name__ + ": " + str(error))
    return result


def paired(left, right, comparator):
    result = {"concurrency": left["concurrency"], "status": "not_yet_archived", "category_ratios_016_over_015": {}, "issues": []}
    if left["status"] != "archived" or right["status"] != "archived":
        if any(run["status"] == "incomplete_or_invalid" for run in (left, right)):
            result.update(status="comparison_unavailable", issues=left["issues"] + right["issues"])
        return result
    compared = comparator.compare([left["stage"], right["stage"]])["runs"][1]
    issues = list(left["issues"] + right["issues"])
    if compared["comparison_status"] != "matched_benchmark_inputs":
        issues.append("Frozen benchmark comparator rejected input/control identity")
    if left["label"] != right["label"] or left["input_identity"]["initial_served_model_names"] != right["input_identity"]["initial_served_model_names"]:
        issues.append("Cache-policy label or actual served-model names differ")
    if left["cache"].get("driver_sha256") != right["cache"].get("driver_sha256"):
        issues.append("Reset driver revision differs")
    result.update(status="matched_benchmark_controls" if not issues else "comparison_unavailable", issues=issues,
                  frozen_input_differences=compared["input_identity_differences_from_first"],
                  initial_payloads_equal=left["input_identity"]["initial_payload_hashes"] == right["input_identity"]["initial_payload_hashes"],
                  server_equivalence="External prerequisite: benchmark manifests do not bind their server-input manifest. Verify recorded target/draft/config/template/defaults before interpreting ratios as deployment comparisons.")
    for name, a in left["categories"].items():
        b = right["categories"].get(name, {})
        eligible = not issues and a.get("offline_verified_category_qualified") is True and b.get("offline_verified_category_qualified") is True
        result["category_ratios_016_over_015"][name] = {"benchmark_control_qualified": eligible,
                    "ratio_subject_to_external_server_equivalence": b["primary_qualified_output_tps"] / a["primary_qualified_output_tps"] if eligible else None,
                    "success_015": a["task_pass_count"], "success_016": b.get("task_pass_count"),
                    "turns_015": a["phases"][a["primary_phase"]]["total_turns"],
                    "turns_016": b.get("phases", {}).get(b.get("primary_phase"), {}).get("total_turns")}
    result["trajectory_note"] = "Generated tool arguments/results and later messages may differ legitimately. Each run's exact feedback chain is independently verified; only shared initial controls must match across deployments. No full-suite speed ranking is produced."
    tasks_b = {task["id"]: task for task in right["tasks"]}
    result["task_trajectory_identity"] = []
    for task in left["tasks"]:
        other = tasks_b.get(task["id"])
        result["task_trajectory_identity"].append({"id": task["id"], "candidate_present": other is not None,
            "exact_request_transcripts_equal": [turn["payload_sha256"] for turn in task["turns"]] == [turn["payload_sha256"] for turn in other["turns"]] if other else None,
            "tool_input_result_sequences_equal": [turn["tool_inputs_sha256"] for turn in task["turns"]] == [turn["tool_inputs_sha256"] for turn in other["turns"]] if other else None,
            "completion_tokens_015": [turn["completion_tokens"] for turn in task["turns"]],
            "completion_tokens_016": [turn["completion_tokens"] for turn in other["turns"]] if other else None})
    return result


def render(report):
    lines = ["# Clean agentic saved-run analysis", "", "Category rates use the frozen cumulative-usage analyzer. Failed tasks and incomplete phase coverage remain visible; a failed complete suite receives no overall ranking.", "",
             "| Run | Concurrency | Category | Correct | Category qualified | Primary phase TPS | Measured/expected turns |512-window turns|Tools|c2 overlap s|", "|---|---:|---|---:|---|---:|---:|---:|---:|---:|"]
    for run in report["runs"]:
        if run["status"] != "archived":
            lines += [f"| {Path(run['root']).name} |{run['concurrency']}| {run['status']} |—|False|—|—|—|—|—|"]
            continue
        for name, category in run["categories"].items():
            phase = category["phases"][category["primary_phase"]]
            rate = f"{category['primary_qualified_output_tps']:.3f}" if category.get("offline_verified_category_qualified") else "unqualified"
            lines += [f"| {Path(run['root']).name} |{run['concurrency']}|{name}|{category['task_pass_count']}/{category['task_count']}|{category['offline_verified_category_qualified']}|{rate}|{phase['measured_turns']}/{phase['expected_phase_turns']}|{phase['fixed512_window_turns']}|{category['tool_execution_count']}|{phase['concurrency']['seconds_with_at_least_two_output_spans']:.3f}|"]
    lines += ["", "Coding primary rates include assistant/tool-call output after each initial burst. Reasoning rates exclude boundary bursts and final answers. Numerator is measured cumulative-token deltas; denominator is the union of active output intervals. C2 rates are aggregate, not per-stream speed. Tool/prefill idle is excluded from this denominator and retained in task/suite-wall metrics in JSON. A category needs at least one512-token window under the frozen rule; qualification does not say every turn has a sustained512-token span.", "",
              "Coding reasoning-only coverage is separately retained and may be incomplete. General short replies and failed strict-answer tasks are not promoted into a speed score. Whole-request speculative counters are not reasoning-phase acceptance. Cache reset occurs once before each entire suite; later tool-history prefixes may be reused. Category comparisons remain conditional on external server/model/template/default equivalence; actual initial payloads, tools, task/test inputs, feedback chains, raw accounting and source hashes are checked here."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate")
    parser.add_argument("--harness-dir", required=True)
    parser.add_argument("--tasks-file", required=True)
    parser.add_argument("--cache-helper", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    destination = Path(args.output)
    if destination.exists():
        parser.error("Use a fresh analysis directory")
    harness = Path(args.harness_dir).resolve()
    for name, expected in PINS.items():
        if sha(harness / name) != expected:
            raise ValueError("Frozen analysis source differs: " + name)
    if sha(args.cache_helper) != CACHE_PIN:
        raise ValueError("Cache helper differs; use exact deployed bytes")
    modules = [module(harness / name, "agentic_reader_" + name.replace(".", "_")) for name in ("compare_runs.py", "agentic_speed.py", "stream_speed.py", "fixtures.py")]
    helper = module(Path(args.cache_helper).resolve(), "agentic_reader_cache")
    roots = [Path(args.baseline).resolve()] + ([Path(args.candidate).resolve()] if args.candidate else [])
    runs = [inventory(root, concurrency, Path(args.tasks_file), modules, helper) for root in roots for concurrency in (1, 2)]
    result = {"runs": runs, "comparisons": [paired(runs[c], runs[c+2], modules[0]) for c in (0, 1)] if len(roots) == 2 else [],
              "reader_sha256": sha(__file__), "frozen_analysis_hashes": PINS, "tasks_file_sha256": sha(args.tasks_file),
              "scope": "Offline saved-artifact reader only; no tool/model execution, endpoint calls, benchmark or source mutation."}
    destination.mkdir(parents=True)
    (destination / "report.json").write_text(json.dumps(safe_json(result), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (destination / "report.md").write_text(render(result), encoding="utf-8")
    print(json.dumps({"output": str(destination), "suites": [{"status": run["status"], "concurrency": run["concurrency"], "issues": run["issues"]} for run in runs]}))


if __name__ == "__main__":
    main()
