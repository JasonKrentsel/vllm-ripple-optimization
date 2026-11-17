"""Read-only output-speed summary of an archived vLLM harness run."""
import argparse
import json
from pathlib import Path
import statistics


def rate_group(tasks, minimum_tokens=0):
    rows = [(task, metric) for task in tasks for metric in task["turn_metrics"]
            if type(metric.get("completion_tokens")) is int and metric["completion_tokens"] >= minimum_tokens
            and not metric.get("error") and metric.get("saw_done")]
    spans = [(task, metric) for task, metric in rows if metric.get("generation_span_normalized_tps") is not None]
    tokens = sum(metric["completion_tokens"] for _, metric in rows)
    seconds = sum(metric["response_s"] for _, metric in rows)
    return {"requests": len(rows), "completion_tokens": tokens, "response_wall_s": seconds,
            "response_wall_output_tps": tokens / seconds if seconds else None,
            "median_generation_span_estimate_tps": statistics.median(metric["generation_span_normalized_tps"] for _, metric in spans) if spans else None,
            "pooled_generation_span_estimate_tps": sum(metric["completion_tokens"] - 1 for _, metric in spans) / sum(metric["last_output_delta_s"] - metric["first_output_delta_s"] for _, metric in spans) if spans else None,
            "generation_span_estimate_range": [min(metric["generation_span_normalized_tps"] for _, metric in spans), max(metric["generation_span_normalized_tps"] for _, metric in spans)] if spans else None,
            "prompt_token_range": [min(metric["usage"]["prompt_tokens"] for _, metric in rows), max(metric["usage"]["prompt_tokens"] for _, metric in rows)] if rows else None,
            "completion_token_range": [min(metric["completion_tokens"] for _, metric in rows), max(metric["completion_tokens"] for _, metric in rows)] if rows else None,
            "median_first_semantic_output_ms": 1000 * statistics.median(metric["first_output_delta_s"] for _, metric in rows if metric.get("first_output_delta_s") is not None) if rows else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory")
    parser.add_argument("--output")
    args = parser.parse_args()
    root = Path(args.run_directory)
    bench = json.loads((root / "agentic-tuning-c1-001/summary.json").read_text(encoding="utf-8"))
    report = {"run": str(root), "suite_pass": bench["pass"], "success_count": bench["success_count"],
              "task_count": bench["task_count"], "wall_s": bench["wall_s"], "categories": {},
              "source_metric_warning": "Archived generation span=(completion_tokens-1)/(last-first semantic output); first burst may contain several tokens. This is an estimate, not per-token device timing."}
    for category in ("general", "reasoning", "coding"):
        tasks = [task for task in bench["tasks"] if task["category"] == category]
        report["categories"][category] = {"tasks": len(tasks), "passed": sum(task["pass"] for task in tasks),
                                          "all_requests": rate_group(tasks),
                                          "requests_at_least_256_tokens": rate_group(tasks, 256),
                                          "passed_task_requests_at_least_256_tokens": rate_group([task for task in tasks if task["pass"]], 256),
                                          "task_wall_s": sum(task["task_s"] for task in tasks)}
    total_tokens = sum(task["turn_metrics"][i]["completion_tokens"] for task in bench["tasks"] for i in range(len(task["turn_metrics"])))
    report["suite_completion_tokens"] = total_tokens
    report["suite_wall_output_tps"] = total_tokens / bench["wall_s"]
    capacity = json.loads((root / "capacity-cold-001/summary.json").read_text(encoding="utf-8"))
    metrics = capacity["request_metrics"]
    starts = [metric["wall_started_unix"] + metric["first_output_delta_s"] for metric in metrics]
    finishes = [metric["wall_started_unix"] + metric["last_output_delta_s"] for metric in metrics]
    report["capacity_c2"] = {"pass": capacity["pass"], "requests": [{"usage": metric["usage"], "response_s": metric["response_s"],
                              "first_output_s": metric["first_output_delta_s"], "generation_span_estimate_tps": metric["generation_span_normalized_tps"]} for metric in metrics],
                              "completion_tokens": sum(metric["completion_tokens"] for metric in metrics),
                              "request_wall_s": max(metric["wall_finished_unix"] for metric in metrics) - min(metric["wall_started_unix"] for metric in metrics),
                              "generation_interval_union_s": max(finishes) - min(starts),
                              "decode_overlap_s": max(0, min(finishes) - max(starts))}
    cap = report["capacity_c2"]
    cap["aggregate_request_wall_output_tps"] = cap["completion_tokens"] / cap["request_wall_s"]
    cap["aggregate_generation_interval_estimate_tps"] = sum(metric["completion_tokens"] - 1 for metric in metrics) / cap["generation_interval_union_s"]
    text = json.dumps(report, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
