"""Offline cumulative-count reasoning windows; no token/time interpolation."""
import math


def interval(points):
    if len(points) < 2:
        return {"available": False, "observed_tokens": 0}
    first, last = points[0], points[-1]
    tokens, seconds = last["count"] - first["count"], last["time"] - first["time"]
    if tokens <= 0 or seconds <= 0:
        return {"available": False, "observed_tokens": 0}
    return {"available": True, "start_s": first["time"], "end_s": last["time"],
            "first_count": first["count"], "last_count": last["count"],
            "observed_tokens": tokens, "duration_s": seconds, "tokens_per_second": tokens / seconds}


def nearest_rank(values, probability):
    ordered = sorted(values)
    return ordered[max(0, math.ceil(probability * len(ordered)) - 1)] if ordered else None


def summarize(windows):
    rates = [window["tokens_per_second"] for window in windows]
    tokens = sum(window["observed_tokens"] for window in windows)
    duration = sum(window["duration_s"] for window in windows)
    return {"window_count": len(windows), "observed_tokens": tokens, "duration_s": duration,
            "pooled_tps": tokens / duration if duration > 0 else None,
            "p10_tps": nearest_rank(rates, .1), "median_tps": nearest_rank(rates, .5),
            "p90_tps": nearest_rank(rates, .9), "percentile_method": "nearest-rank; windows unweighted"}


def analyze(records, final_completion_tokens=None, target_tokens=1024, first_window_tokens=512):
    """Select the same conservative first-reasoning-block interior as speed v1.

    A count repeated on reasoning and content/tool events is ambiguous and is
    excluded. First/last pure reasoning points are excluded as boundary bursts.
    A window ends at an actual observed counter reaching its target, so it can
    contain more than target_tokens. The endpoint anchors the next window.
    """
    if target_tokens < 1 or first_window_tokens < 1:
        raise ValueError("Window targets must be positive")
    counts, points, errors = {}, [], []
    last_count, last_time = 0, -math.inf
    first_reasoning, first_other = None, None
    for row_number, record in enumerate(records, 1):
        event, elapsed = record.get("event"), record.get("elapsed_s")
        if not isinstance(event, dict) or type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < last_time:
            errors.append(f"Invalid event or nonmonotonic timestamp at row {row_number}")
            continue
        last_time = elapsed
        tags, role_only = set(), False
        for choice in event.get("choices", []):
            if choice.get("index", 0) != 0:
                errors.append("Multiple completion choices are unsupported")
            delta = choice.get("delta") or {}
            if delta.get("reasoning") or delta.get("reasoning_content"):
                tags.add("reasoning")
            if delta.get("content"):
                tags.add("content")
            if delta.get("tool_calls"):
                tags.add("tool")
            if "role" in delta and not tags and not choice.get("finish_reason"):
                role_only = True
        if "reasoning" in tags and first_reasoning is None:
            first_reasoning = elapsed
        if first_reasoning is not None and tags - {"reasoning"} and first_other is None:
            first_other = elapsed
        count = (event.get("usage") or {}).get("completion_tokens")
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
        value = counts.setdefault(count, {"count": count, "tags": set(), "reasoning_time": None})
        value["tags"].update(tags)
        if "reasoning" in tags and value["reasoning_time"] is None:
            value["reasoning_time"] = elapsed
        if not points or count > points[-1]["count"]:
            points.append({"count": count, "time": elapsed})
    if type(final_completion_tokens) is int and points and points[-1]["count"] != final_completion_tokens:
        errors.append("Last cumulative count disagrees with final server usage")
    pure = [{"count": value["count"], "time": value["reasoning_time"]} for value in counts.values()
            if value["tags"] == {"reasoning"} and value["reasoning_time"] is not None
            and (first_other is None or value["reasoning_time"] < first_other)]
    pure.sort(key=lambda point: point["time"])
    inner = pure[1:-1] if len(pure) >= 4 and not errors else []
    whole = interval(inner)
    first = {"available": False, "target_tokens": first_window_tokens}
    if inner:
        end = next((index for index, point in enumerate(inner[1:], 1)
                    if point["count"] - inner[0]["count"] >= first_window_tokens), None)
        if end is not None:
            first = {**interval([inner[0], inner[end]]), "target_tokens": first_window_tokens}
    windows, anchor = [], 0
    for index in range(1, len(inner)):
        if inner[index]["count"] - inner[anchor]["count"] < target_tokens:
            continue
        window = interval([inner[anchor], inner[index]])
        if not window["available"]:
            errors.append("Nonpositive duration for completed reasoning window")
            break
        midpoint = ((window["first_count"] + window["last_count"]) / 2 - inner[0]["count"]) / whole["observed_tokens"]
        position = "early" if midpoint < 1/3 else "middle" if midpoint < 2/3 else "late"
        window.update(index=len(windows), target_tokens=target_tokens,
                      overshoot_tokens=window["observed_tokens"] - target_tokens,
                      position=position, midpoint_fraction_of_interior_tokens=midpoint)
        windows.append(window)
        anchor = index
    tail = interval([inner[anchor], inner[-1]]) if inner else {"available": False, "observed_tokens": 0}
    tail["included_in_window_percentiles"] = False
    if errors:
        # Corrupt telemetry cannot produce a useful speed claim, even if some
        # earlier intervals looked plausible.
        whole, first, windows, tail = {"available": False, "observed_tokens": 0}, {"available": False}, [], {"available": False, "observed_tokens": 0}
    return {"counter_errors": list(dict.fromkeys(errors)), "reasoning_only_counter_points": len(pure),
            "interior_counter_points": len(inner), "full_interior": whole,
            "first_fixed_window": first, "window_target_tokens": target_tokens, "windows": windows,
            "window_summary": summarize(windows),
            "position_summaries": {position: summarize([window for window in windows if window["position"] == position])
                                   for position in ("early", "middle", "late")},
            "incomplete_tail": tail,
            "definition": "Client-observed cumulative-token deltas over actual SSE timestamps. No interpolation. Window endpoint is reused as next anchor; intervals do not overlap.",
            "limitations": "First reasoning block only; mixed and first/last pure reasoning bursts excluded. Percentiles describe observed windows of this answer, not independent trials. No whole-request acceptance is attributed to reasoning."}
