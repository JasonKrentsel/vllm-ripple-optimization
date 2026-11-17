#!/usr/bin/env python3
"""Compare completed harness benchmarks; retain failures and metric coverage."""
import argparse
import json
from pathlib import Path
import statistics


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
              "benchmark_configuration": {k: manifest["args"].get(k) for k in ["mode", "split", "categories", "repeats", "concurrency", "max_tokens", "max_turns", "temperature", "tasks_file"]}}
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
        matched = []
        for task in data["tasks"]:
            base = base_tasks.get((task["id"], task["repetition"]))
            if base and base["pass"] and task["pass"]:
                matched.append(base["task_s"] / task["task_s"])
        summary["configuration_differences_from_first"] = differences
        summary["paired_successful_tasks"] = len(matched)
        summary["median_paired_task_speedup_vs_first"] = statistics.median(matched) if matched and not differences else None
        summary["comparison_note"] = "Speedup uses only pairs that pass in both runs; always inspect success-rate differences and excluded pairs. Configuration mismatch suppresses speedup."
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
