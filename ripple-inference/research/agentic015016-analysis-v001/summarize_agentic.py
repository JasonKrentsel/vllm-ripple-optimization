"""Format the already audited saved agentic comparison; never run tools or inference."""
import copy
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def ignore_runtime_tool_ids(value):
    """Ignore only transport IDs; preserve arguments, messages, reasoning and content."""
    result = copy.deepcopy(value)
    for message in result.get("messages", [result]):
        if "tool_call_id" in message:
            message["tool_call_id"] = "<runtime-tool-id>"
        for call in message.get("tool_calls", []) or []:
            if "id" in call:
                call["id"] = "<runtime-tool-id>"
    return result


def main():
    source = HERE / "paired-agentic015-016-reviewed" / "report.json"
    report = read(source)
    assert all(run["status"] == "archived" and run["controls_pass"] and not run["issues"] for run in report["runs"])
    runs = []
    for run in report["runs"]:
        summary = read(Path(run["stage"]) / "summary.json")
        categories = {}
        for category, data in run["categories"].items():
            phase = data["phases"][data["primary_phase"]]
            reason = data["phases"]["reasoning_inner"]
            categories[category] = {
                "quality": [data["task_pass_count"], data["task_count"]],
                "qualified": data["offline_verified_category_qualified"],
                "primary_phase": data["primary_phase"],
                "primary_qualified_tps": data["primary_qualified_output_tps"],
                "completion_tokens": phase["actual_all_turn_completion_tokens"],
                "observed_phase_tokens": phase["observed_tokens"],
                "active_union_s": phase["active_interval_union_s"],
                "primary_turns_measured_expected": [phase["measured_turns"], phase["expected_phase_turns"]],
                "fixed512_window_turns": phase["fixed512_window_turns"],
                "tool_executions": data["tool_execution_count"],
                "seconds_two_output_spans": phase["concurrency"]["seconds_with_at_least_two_output_spans"],
                "reasoning_secondary_measured_expected": [reason["measured_turns"], reason["expected_phase_turns"]],
                "reasoning_secondary_complete_coverage": reason["complete_expected_turn_interval_coverage"],
                "reasoning_secondary_complete_tps": reason["complete_coverage_aggregate_active_output_tps"],
                "whole_request_speculation": run["whole_request_speculation"][category],
            }
        runs.append({"run": Path(run["root"]).name, "concurrency": run["concurrency"],
                     "quality": [run["success_count"], run["task_count"]], "suite_qualified": run["suite_qualified"],
                     "suite_wall_s": summary["wall_s"], "completion_tokens": summary["completion_tokens"],
                     "failed_task_ids": [task["id"] for task in run["tasks"] if not task["pass"]],
                     "sampled_nvml_peak_bytes": run["telemetry"]["sampled_peak_gpu_memory_bytes"],
                     "no_observed_preemptions": run["telemetry"]["no_observed_preemptions_or_retractions"],
                     "cache_suite_deltas": run["cache"]["suite_counter_deltas"], "categories": categories})
    identities = []
    for concurrency in (1, 2):
        left, right = [Path(run["stage"]) for run in report["runs"] if run["concurrency"] == concurrency]
        rows = []
        for path in sorted(left.rglob("request.json")):
            relative = path.relative_to(left)
            request_a, request_b = read(path), read(right / relative)
            message_a = read(path.with_name("response.json"))["message"]
            message_b = read((right / relative).with_name("response.json"))["message"]
            normalized_requests = [canonical_hash(ignore_runtime_tool_ids(x)) for x in (request_a, request_b)]
            normalized_messages = [canonical_hash(ignore_runtime_tool_ids(x)) for x in (message_a, message_b)]
            rows.append({"request": relative.as_posix(), "raw_request_bytes_equal": sha(path) == sha(right / relative),
                         "request_hashes_ignoring_only_runtime_tool_ids": normalized_requests,
                         "request_equal_ignoring_only_runtime_tool_ids": normalized_requests[0] == normalized_requests[1],
                         "message_hashes_ignoring_only_runtime_tool_ids": normalized_messages,
                         "message_equal_ignoring_only_runtime_tool_ids": normalized_messages[0] == normalized_messages[1]})
        identities.append({"concurrency": concurrency, "requests": rows,
                           "equal_normalized_request_count": sum(row["request_equal_ignoring_only_runtime_tool_ids"] for row in rows),
                           "equal_normalized_message_count": sum(row["message_equal_ignoring_only_runtime_tool_ids"] for row in rows),
                           "count": len(rows)})
    result = {"source": str(source), "source_sha256": sha(source), "formatter_sha256": sha(__file__),
              "reader_sha256": report["reader_sha256"], "runs": runs, "comparisons": report["comparisons"],
              "trajectory_identity": identities,
              "limits": ["Small fixed tuning set, one suite per concurrency per deployment; no uncertainty estimate.",
                         "All four full suites remain 10/12 and unqualified; only coding/reasoning categories qualify.",
                         "Ratios require external effective server/model/template/default equivalence; agentic manifests do not bind server manifests.",
                         "C2 primary rates divide phase-token deltas by union of client-observed active intervals, excluding tools/prefill idle.",
                         "Whole-request speculation counters are never attributed to reasoning or another phase.",
                         "Generated tool inputs/results may legitimately differ; each feedback chain is independently audited."]}
    (HERE / "AGENTIC-015-016.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    lines = ["# Clean agentic 015 versus 016", "",
             "Coding and reasoning pass all four tasks in each run. Their measured output rates improve with the FP8-draft candidate on this small fixed tuning suite. Every full suite remains **10/12**, so there is no overall-suite or general-category winner.", "",
             "| Category / phase | Concurrency | 015 TPS | 016 TPS | Change | Completion tokens 015 → 016 |",
             "|---|---:|---:|---:|---:|---:|"]
    for concurrency in (1, 2):
        left, right = [run for run in runs if run["concurrency"] == concurrency]
        comparison = next(item for item in report["comparisons"] if item["concurrency"] == concurrency)
        for category in ("coding", "reasoning"):
            a, b = left["categories"][category], right["categories"][category]
            ratio = comparison["category_ratios_016_over_015"][category]["ratio_subject_to_external_server_equivalence"]
            lines.append(f"| {category} / {a['primary_phase']} | {concurrency} | {a['primary_qualified_tps']:.3f} | {b['primary_qualified_tps']:.3f} | {(ratio-1)*100:+.2f}% | {a['completion_tokens']} → {b['completion_tokens']} |")
    lines += ["", "C1 is pooled sequential active generation; C2 is aggregate over the union of observed output intervals. Coding includes assistant/tool-call output after each first burst. Reasoning excludes ambiguous boundary bursts and final answers. Prefill, tool execution and idle gaps are excluded from these generation denominators and remain in saved wall metrics. Ratios are conditional on the separately recorded effective server/model/template/default equivalence; the agentic manifests themselves do not bind server manifests.", "",
              "All 96 saved HTTP requests pass the offline accounting and control audit: shared initial prompts/tools/sampling; actual tool feedback; saved read/write file state; final test inputs; final cumulative usage; raw stream phase accounting; cache-reset evidence; and sampled memory. The frozen comparator reports no benchmark-input mismatch. Quality uses the saved frozen-harness validation outcomes; this reader does not rerun generated code/oracles or reconstruct response text from raw SSE. It checks the saved response/feedback chain and stream accounting independently. Neither benchmark code nor old data was changed.", "",
              "At C1, all 24 corresponding requests and all 24 assistant messages are identical after removing only runtime tool-call IDs. This includes exact reasoning/content and function arguments, compared by hashes without publishing reasoning text. Raw later requests differ because those IDs differ. Completion lengths and actual tool input/results match throughout. At C2, only 18/24 normalized requests and 14/24 assistant messages match; natural trajectories and lengths differ, so these are finite-suite deployment comparisons rather than same-output kernel measurements.", "",
              "Each suite contains four actual read→write→test→final-answer coding loops: 16 assistant turns, 12 tool executions, and four final external validations. Primary coding spans are measurable on all 16 turns, but only two turns supply a 512-token window. Reasoning has four measured turns and three 512-token windows. Coding's secondary reasoning-only coverage remains incomplete: 5/14 expected turns at C1 and 6/14 at C2, for both deployments; it receives no complete-category reasoning-only speed ranking.", "",
              "The same two general tasks fail in every suite. `general_field_projection` includes an excluded east-region record: both 015 suites and 016 C1 also omit a required west-region record, while 016 C2 includes all three records. `general_time_order` is wrong and adds prose in both C1 runs and 016 C2; 015 C2 contains the correct sequence but violates the exact-output instruction with extra prose. These are preserved natural-stop failures, not truncations. General responses are also too short for sustained-speed coverage (no 512-token window). No oracle or output was regraded.", "",
              "C2 coding output overlap grows 8.109→8.403 seconds; reasoning overlap grows 22.598→24.871 seconds. The reasoning output count also grows 7,094→8,078 tokens. The aggregate increases therefore must not be read as identical-work latency reductions or steady-state capacity results. The separate fixed-pair matrix shows mixed C2 aggregate results, including regressions; this agentic suite does not establish a universal FP8-draft winner.", "",
              "| Run | C | Correct | Completion tokens | Whole-suite wall seconds | Sampled NVML peak bytes |",
              "|---|---:|---:|---:|---:|---:|"]
    for run in runs:
        lines.append(f"| {run['run']} | {run['concurrency']} | 10/12 | {run['completion_tokens']} | {run['suite_wall_s']:.3f} | {run['sampled_nvml_peak_bytes']} |")
    lines += ["", "Wall values include prefill/tools/idle and are supporting diagnostics, not decode TPS. No observed preemptions occur. Memory passes the 70,000,000,000-byte constraint; it is not ranked. Reset occurs once before each full suite, and later tool-history prefixes may be reused. Full cache counters and whole-request proposed/verified/accepted/round counts are retained in JSON. Those counters cannot establish reasoning-phase acceptance or speculative speedup without a matched no-speculation control.", "",
              "This is one run of a small tuning set at each concurrency, with no repetition-based uncertainty estimate or held-out quality claim. Detailed evidence: `paired-agentic015-016-reviewed/report.json`; request/message identity hashes and concise metrics: `AGENTIC-015-016.json`."]
    (HERE / "AGENTIC-015-016.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"runs": len(runs), "requests_audited": 96, "identity_counts": [{k:v for k,v in x.items() if k != "requests"} for x in identities]}))


if __name__ == "__main__":
    main()
