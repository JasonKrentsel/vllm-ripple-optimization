"""Read-only audit of saved concurrent-capacity artifacts. Never calls a server.

This strengthens the stable harness check by correlating running-request samples
with the decode interval intersection, rather than using an unrelated maximum.
It does not turn sampled telemetry into an allocation-level or scheduler proof.
"""
import argparse
import json
from pathlib import Path
from telemetry import METRIC_NAMES, metric_name, normalized_server_metrics, single_engine_total_series


def audit(summary, samples):
    engine = summary.get("engine", summary.get("telemetry", {}).get("engine", "vllm"))
    if engine not in METRIC_NAMES:
        raise ValueError("Unsupported engine for capacity evidence: " + str(engine))
    metrics = summary.get("request_metrics", [])
    intervals = []
    for metric in metrics:
        first, last = metric.get("first_output_delta_s"), metric.get("last_output_delta_s")
        if first is None or last is None:
            continue
        intervals.append((metric["wall_started_unix"] + first, metric["wall_started_unix"] + last))
    interval = None
    if len(intervals) == len(metrics) and len(metrics) >= 2:
        start, finish = max(x[0] for x in intervals), min(x[1] for x in intervals)
        if finish > start:
            interval = [start, finish]
    correlated = []
    if interval:
        for sample in samples:
            if interval[0] <= sample["wall_unix"] <= interval[1]:
                running = normalized_server_metrics(sample.get("server", {}), engine)["running_requests"]
                if running is not None and running >= summary["concurrency"]:
                    correlated.append(sample["wall_unix"])
    preemptions = {key: value for key, value in summary.get("telemetry", {}).get("counter_deltas", {}).items()
                   if metric_name(key) == METRIC_NAMES[engine]["interruptions"] and single_engine_total_series(key)}
    no_preemptions = all(type(v) in (int, float) and v == 0 for v in preemptions.values()) if preemptions else None
    prompt_tokens = [(m.get("usage") or {}).get("prompt_tokens") for m in metrics]
    completion_tokens = [(m.get("usage") or {}).get("completion_tokens") for m in metrics]
    return {"engine": engine, "original_harness_pass": summary.get("pass"), "decode_intersection_unix": interval,
            "running_samples_inside_decode_intersection": len(correlated),
            "running_sample_timestamps": correlated, "preemption_counter_deltas": preemptions,
            "no_observed_preemptions": no_preemptions,
            "interruption_kind": METRIC_NAMES[engine]["interruption_kind"],
            "interruption_counter_deltas": preemptions,
            "no_observed_preemptions_or_retractions": no_preemptions,
            "strict_sampled_overlap_gate_pass": bool(summary.get("pass") and correlated and no_preemptions is True),
            "server_prompt_tokens": prompt_tokens, "server_completion_tokens": completion_tokens,
            "limitations": ["First/last output delimit an interval; a request can pause within it. SSE chunks are not tokens.",
                            "Running gauge correlation plus zero measured preemptions/retractions is supporting evidence, not a complete scheduler trace.",
                            "Legacy no_observed_preemptions means the selected engine interruption signal: vLLM preemption or SGLang retraction. These events are not identical.",
                            "No interruption counter means unverified, not zero. A reset is not a pass.",
                            "Sampled memory does not prove absence of shorter transient peaks."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory")
    args = parser.parse_args()
    directory = Path(args.run_directory)
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    samples = [json.loads(line) for line in (directory / "telemetry.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    result = audit(summary, samples)
    output = directory / "capacity-evidence.json"
    if output.exists():
        parser.error("capacity-evidence.json already exists; preserve the previous audit")
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
