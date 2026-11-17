"""Cumulative-usage timing, including conservative reasoning-interior windows."""
import json
from pathlib import Path


def interval_measure(points, target_tokens):
    result = {"available": False, "observed_tokens": 0, "duration_s": None, "tokens_per_second": None,
              "fixed_target_tokens": target_tokens, "fixed_window_complete": False}
    if len(points) < 2:
        return result
    first, last = points[0], points[-1]
    tokens, duration = last["count"] - first["count"], last["time"] - first["time"]
    if tokens <= 0 or duration <= 0:
        return result
    result.update(available=True, observed_tokens=tokens, duration_s=duration, tokens_per_second=tokens / duration,
                  start_s=first["time"], end_s=last["time"], first_count=first["count"], last_count=last["count"])
    end = next((point for point in points[1:] if point["count"] - first["count"] >= target_tokens), None)
    if end is not None and end["time"] > first["time"]:
        actual_tokens, seconds = end["count"] - first["count"], end["time"] - first["time"]
        result.update(fixed_window_complete=True, fixed_window_actual_tokens=actual_tokens,
                      fixed_window_s=seconds, fixed_window_tps=actual_tokens / seconds,
                      fixed_window_start_s=first["time"], fixed_window_end_s=end["time"])
    return result


def analyze_events(records, final_completion_tokens=None, window_tokens=512):
    points, counted, errors = [], {}, []
    last_count = 0
    first_reasoning_time = None
    first_other_after_reasoning = None
    for record in records:
        event, elapsed = record["event"], record["elapsed_s"]
        tags = set()
        role_only = False
        for choice in event.get("choices", []):
            delta = choice.get("delta") or {}
            if delta.get("reasoning") or delta.get("reasoning_content"):
                tags.add("reasoning")
            if delta.get("content"):
                tags.add("content")
            if delta.get("tool_calls"):
                tags.add("tool")
            if "role" in delta and not tags and not choice.get("finish_reason"):
                role_only = True
        if "reasoning" in tags and first_reasoning_time is None:
            first_reasoning_time = elapsed
        if first_reasoning_time is not None and tags - {"reasoning"} and first_other_after_reasoning is None:
            first_other_after_reasoning = elapsed
        usage = event.get("usage") or {}
        count = usage.get("completion_tokens")
        if count is None or role_only:
            continue
        if type(count) is not int or count < 0:
            errors.append("Invalid cumulative completion count")
            continue
        if count < last_count:
            errors.append("Cumulative completion count decreased")
        last_count = max(last_count, count)
        if count <= 0:
            continue
        item = counted.setdefault(count, {"count": count, "time": elapsed, "tags": set(), "reasoning_time": None})
        item["tags"].update(tags)
        if "reasoning" in tags and item["reasoning_time"] is None:
            item["reasoning_time"] = elapsed
        if not points or count > points[-1]["count"]:
            points.append({"count": count, "time": elapsed})
    if type(final_completion_tokens) is int and points and points[-1]["count"] != final_completion_tokens:
        errors.append("Last cumulative count disagrees with final server usage")
    pure = [{"count": value["count"], "time": value["reasoning_time"]}
            for value in counted.values() if value["tags"] == {"reasoning"} and value["reasoning_time"] is not None
            and (first_other_after_reasoning is None or value["reasoning_time"] < first_other_after_reasoning)]
    pure.sort(key=lambda point: point["time"])
    # Opening/closing bursts and mixed reasoning+content counters are excluded.
    # Inner deltas use actual cumulative counts, never text re-tokenization.
    interior = pure[1:-1] if len(pure) >= 4 else []
    all_rate = interval_measure([] if errors else points, window_tokens)
    reasoning = interval_measure([] if errors else interior, window_tokens)
    return {"counter_errors": errors, "positive_counter_points": len(points),
            "post_first_burst": all_rate, "reasoning_inner": reasoning,
            "reasoning_only_counter_points": len(pure), "reasoning_boundary_points_excluded": min(2, len(pure)),
            "reasoning_observed_duration_s": pure[-1]["time"] - pure[0]["time"] if len(pure) >= 2 else None,
            "definition": "Cumulative completion-count deltas / client event time. Equal counts are deduplicated; first burst is fully excluded. Reasoning excludes mixed semantic counts and first/last reasoning-only counter points.",
            "limitations": "Client-observed counter delivery timing, not device kernel timing. Parser buffering and reasoning boundary bursts remain explicit. No whole-request speculative counters are attributed to a phase."}


def analyze_stream(path, final_completion_tokens=None, window_tokens=512):
    records = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    return analyze_events(records, final_completion_tokens, window_tokens)


def union_seconds(intervals):
    total, end = 0.0, None
    for start, finish in sorted(intervals):
        if end is None or start > end:
            total += finish - start
            end = finish
        elif finish > end:
            total += finish - end
            end = finish
    return total


def aggregate(results, phase):
    selected = [(result, result["speed"][phase]) for result in results if result["speed"][phase].get("available")]
    if len(selected) != len(results) or not selected:
        return {"available": False}
    intervals = [(result["metrics"]["wall_started_unix"] + rate["start_s"],
                  result["metrics"]["wall_started_unix"] + rate["end_s"]) for result, rate in selected]
    tokens = sum(rate["observed_tokens"] for _, rate in selected)
    union = union_seconds(intervals)
    envelope = max(end for _, end in intervals) - min(start for start, _ in intervals)
    overlap = max(0, min(end for _, end in intervals) - max(start for start, _ in intervals)) if len(intervals) > 1 else None
    return {"available": union > 0, "observed_tokens": tokens, "union_duration_s": union,
            "aggregate_active_interval_tps": tokens / union if union else None,
            "envelope_duration_s": envelope, "aggregate_envelope_tps": tokens / envelope if envelope else None,
            "all_request_phase_overlap_s": overlap,
            "note": "Union excludes periods when no selected phase is active. Envelope includes gaps. Zero overlap is not simultaneous phase execution."}
