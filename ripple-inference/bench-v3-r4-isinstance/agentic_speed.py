"""Measured per-turn and aggregate output rates for real tool-loop artifacts.

Tool idle, prefill and answer checking are not part of active generation spans.
Missing/one-burst spans stay uncovered; failed tasks remain in raw aggregates.
"""
import csv
import json
from pathlib import Path
from stream_speed import union_seconds, finite_number, safe_ratio, valid_count, valid_rate


def interval_concurrency(intervals):
    events = {}
    for start, end in intervals:
        if end > start:
            events[start] = events.get(start, 0) + 1
            events[end] = events.get(end, 0) - 1
    active, maximum, overlap, previous = 0, 0, 0.0, None
    for timestamp, delta in sorted(events.items()):
        if previous is not None and active >= 2:
            overlap += timestamp - previous
        active += delta
        maximum = max(maximum, active)
        previous = timestamp
    return {"maximum_simultaneous_observed_turn_spans": maximum,
            "seconds_with_at_least_two_output_spans": overlap,
            "note": "Client-observed interval overlap; not an independent GPU-kernel concurrency measurement."}


def phase_summary(tasks, phase):
    turns = [(task, index, metric) for task in tasks for index, metric in enumerate(task.get("turn_metrics", []))]
    selected, missing, no_phase, intervals = [], [], 0, []
    total_completion = 0
    completion_complete = True
    for task, index, metric in turns:
        completion = metric.get("completion_tokens")
        if valid_count(completion):
            total_completion += completion
        else:
            completion_complete = False
        speed = metric.get("cumulative_output_speed") or {}
        rate = speed.get(phase) or {}
        if not valid_count(completion) or speed.get("final_usage_reconciled") is not True:
            missing.append({"task_id": task["id"], "repetition": task.get("repetition"), "turn": index,
                            "reason": "Valid final completion usage and explicit reconciliation are required"})
            continue
        if phase == "reasoning_inner" and metric.get("first_reasoning_delta_s") is None and not speed.get("reasoning_only_counter_points"):
            no_phase += 1
            continue
        wall_start = metric.get("wall_started_unix")
        if not valid_rate(rate) or speed.get("counter_errors") or not finite_number(wall_start):
            missing.append({"task_id": task["id"], "repetition": task.get("repetition"), "turn": index,
                            "reason": speed.get("counter_errors") or "No measurable interval: missing counters, boundary-only reasoning, or one output burst"})
            continue
        interval = (wall_start + rate["start_s"], wall_start + rate["end_s"])
        if not all(finite_number(value) for value in interval) or interval[1] <= interval[0]:
            missing.append({"task_id": task["id"], "turn": index, "reason": "Invalid absolute interval"})
            continue
        intervals.append(interval)
        selected.append((task, metric, rate))
    token_sum = sum(rate["observed_tokens"] for _, _, rate in selected)
    union = union_seconds(intervals) if intervals else 0.0
    service = sum(rate["duration_s"] for _, _, rate in selected)
    envelope = max(end for _, end in intervals) - min(start for start, _ in intervals) if intervals else None
    complete = bool(selected) and not missing
    count = len(selected)
    return {"phase": phase, "available": bool(selected) and union > 0,
            "total_turns": len(turns), "turns_without_this_phase": no_phase,
            "expected_phase_turns": len(turns) - no_phase, "measured_turns": count,
            "unmeasured_turns": missing, "complete_expected_turn_interval_coverage": complete,
            "fixed512_window_turns": sum(bool(rate.get("fixed_window_complete")) for _, _, rate in selected),
            "observed_tokens": token_sum, "active_interval_union_s": union,
            "aggregate_active_output_tps": token_sum / union if union > 0 else None,
            "complete_coverage_aggregate_active_output_tps": token_sum / union if complete and union > 0 else None,
            "sum_turn_generation_s": service,
            "pooled_per_turn_output_tps": token_sum / service if service > 0 else None,
            "generation_envelope_s": envelope,
            "observed_tokens_per_generation_envelope_second": token_sum / envelope if envelope and envelope > 0 else None,
            "actual_all_turn_completion_tokens": total_completion if completion_complete else None,
            "concurrency": interval_concurrency(intervals),
            "numerator_note": "Cumulative server-token deltas inside selected intervals; excludes each initial burst and reasoning boundary bursts. Not all completion tokens.",
            "denominator_note": "Active union excludes gaps between observed spans. Pooled per-turn uses summed span durations and counts overlapping durations twice. Generation envelope includes tool/prefill gaps between the first and last selected span.",
            "coverage_note": "When coverage is incomplete, aggregate_active_output_tps describes only explicitly measured spans. It is not a complete task/category generation-rate claim. Failed tasks remain present."}


def summarize_tasks(tasks, configured_concurrency=1, memory_gate=None):
    phases = {phase: phase_summary(tasks, phase) for phase in ("post_first_burst", "reasoning_inner")}
    wall_intervals = [(task["wall_started_unix"], task["wall_finished_unix"]) for task in tasks
                      if type(task.get("wall_started_unix")) in (int, float) and type(task.get("wall_finished_unix")) in (int, float)]
    wall_complete = len(wall_intervals) == len(tasks) and bool(tasks)
    wall = max(end for _, end in wall_intervals) - min(start for start, _ in wall_intervals) if wall_complete else None
    tools = [tool for task in tasks for tool in task.get("tools_executed", [])]
    tool_intervals = [(tool["wall_started_unix"], tool["wall_finished_unix"]) for tool in tools
                      if type(tool.get("wall_started_unix")) in (int, float) and type(tool.get("wall_finished_unix")) in (int, float)]
    tokens = phases["post_first_burst"]["actual_all_turn_completion_tokens"]
    quality = bool(tasks) and all(task.get("pass") is True for task in tasks)
    primary_phase = "reasoning_inner" if tasks and all(task.get("category") == "reasoning" for task in tasks) else "post_first_burst"
    primary = phases[primary_phase]
    overlap_pass = configured_concurrency == 1 or primary["concurrency"]["seconds_with_at_least_two_output_spans"] > 0
    qualifying = bool(quality and memory_gate is True and finite_number(primary["aggregate_active_output_tps"])
                      and primary["aggregate_active_output_tps"] > 0 and primary["complete_expected_turn_interval_coverage"]
                      and primary["fixed512_window_turns"] and overlap_pass)
    return {"task_count": len(tasks), "task_pass_count": sum(task.get("pass") is True for task in tasks),
            "all_tasks_pass": quality, "configured_concurrency": configured_concurrency,
            "memory_gate_pass": memory_gate, "primary_phase": primary_phase,
            "primary_observed_span_output_tps": primary["aggregate_active_output_tps"],
            "primary_speed_ranking_eligible": qualifying,
            "primary_qualified_output_tps": primary["aggregate_active_output_tps"] if qualifying else None,
            "primary_overlap_gate_pass": overlap_pass, "phases": phases,
            "task_wall_envelope_s": wall,
            "actual_completion_tokens_per_task_wall_envelope_second": tokens / wall if tokens is not None and wall and wall > 0 else None,
            "tool_execution_count": len(tools), "tools_with_duration": len(tool_intervals),
            "sum_tool_execution_s": sum(end - start for start, end in tool_intervals),
            "tool_execution_union_s": union_seconds(tool_intervals) if tool_intervals else 0.0,
            "wall_note": "Task wall envelopes include prefill, stream transport and actual tool execution/idle gaps; interleaved other-category work can also occupy category envelopes. Final external validation follows the preserved legacy task timer. Suite wall includes that validation and executor overhead.",
            "speculation_note": "Per-turn speculative counters are whole-request only; do not attribute them to reasoning or other phases.",
            "qualification_note": "Quality, complete phase-interval coverage, at least one 512-token observed window, c2 overlap when requested, and complete under-limit NVML evidence gate primary ranking. Tiny/unmeasured turns and failures remain visible."}


def benchmark_speed(tasks, configured_concurrency, memory_gate, suite_wall_s):
    categories = {category: summarize_tasks([task for task in tasks if task["category"] == category], configured_concurrency, memory_gate)
                  for category in sorted({task["category"] for task in tasks})}
    all_tasks = summarize_tasks(tasks, configured_concurrency, memory_gate)
    tokens = all_tasks["phases"]["post_first_burst"]["actual_all_turn_completion_tokens"]
    return {"measurement_version": "cumulative-agentic-v3-r2", "configured_concurrency": configured_concurrency,
            "categories": categories, "all_tasks": all_tasks,
            "suite_wall_s": suite_wall_s,
            "actual_completion_tokens_per_suite_wall_second": tokens / suite_wall_s if tokens is not None and suite_wall_s > 0 else None,
            "suite_wall_scope": "Includes prefill, output, actual tool calls, final test validation, inter-task idle, executor overhead and the final telemetry settling wait. Not decode-only throughput."}


def write_reports(directory, benchmark):
    """Convenient exports; raw requests/streams and summary remain authoritative."""
    output = Path(directory)
    report = benchmark["measured_output_speed"]
    (output / "output-speed.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    turns = []
    for task in benchmark["tasks"]:
        for index, metric in enumerate(task["turn_metrics"]):
            speed = metric.get("cumulative_output_speed") or {}
            row = {"task_id": task["id"], "repetition": task.get("repetition"), "category": task["category"],
                   "task_pass": task["pass"], "turn": index, "completion_tokens": metric.get("completion_tokens"),
                   "finish_reason": metric.get("finish_reason"), "error": json.dumps(metric.get("error")),
                   "counter_errors": json.dumps(speed.get("counter_errors", []))}
            for phase in ("post_first_burst", "reasoning_inner"):
                rate = speed.get(phase) or {}
                for field in ("available", "observed_tokens", "duration_s", "tokens_per_second", "fixed_window_tps", "fixed_window_actual_tokens"):
                    row[phase + "_" + field] = rate.get(field)
            turns.append(row)
    categories = []
    for name, category in report["categories"].items():
        primary = category["phases"][category["primary_phase"]]
        categories.append({"category": name, "configured_concurrency": category["configured_concurrency"],
                           "tasks": category["task_count"], "tasks_passed": category["task_pass_count"],
                           "primary_phase": category["primary_phase"], "memory_gate": category["memory_gate_pass"],
                           "primary_speed_ranking_eligible": category["primary_speed_ranking_eligible"],
                           "primary_qualified_output_tps": category["primary_qualified_output_tps"],
                           "observed_span_output_tps": category["primary_observed_span_output_tps"],
                           "measured_turns": primary["measured_turns"], "expected_phase_turns": primary["expected_phase_turns"],
                           "complete_turn_interval_coverage": primary["complete_expected_turn_interval_coverage"],
                           "fixed512_window_turns": primary["fixed512_window_turns"],
                           "observed_tokens": primary["observed_tokens"], "active_interval_union_s": primary["active_interval_union_s"],
                           "sum_turn_generation_s": primary["sum_turn_generation_s"], "pooled_per_turn_output_tps": primary["pooled_per_turn_output_tps"],
                           "seconds_with_two_output_spans": primary["concurrency"]["seconds_with_at_least_two_output_spans"],
                           "task_wall_envelope_s": category["task_wall_envelope_s"],
                           "actual_completion_tokens_per_task_wall_envelope_second": category["actual_completion_tokens_per_task_wall_envelope_second"],
                           "tool_execution_union_s": category["tool_execution_union_s"]})
    for name, rows in (("output-speed-turns.csv", turns), ("output-speed-categories.csv", categories)):
        with (output / name).open("w", newline="", encoding="utf-8") as handle:
            if rows:
                writer = csv.DictWriter(handle, list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
