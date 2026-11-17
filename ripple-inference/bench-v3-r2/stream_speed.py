"""Strict input/reconciliation guard around the preserved phase algorithm."""
import json
import math
from pathlib import Path
from stream_speed_v1 import analyze_events as frozen_analyze_events
from stream_speed_v1 import aggregate, interval_measure, union_seconds

MAX_SAFE_COUNT = 2**53 - 1


def finite_number(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def valid_count(value, limit=MAX_SAFE_COUNT):
    return type(value) is int and 0 <= value <= min(limit, MAX_SAFE_COUNT)


def safe_ratio(numerator, denominator):
    if not finite_number(numerator) or not finite_number(denominator) or denominator <= 0:
        return None
    try:
        ratio = numerator / denominator
        return ratio if finite_number(ratio) else None
    except (OverflowError, ZeroDivisionError):
        return None


def unavailable(errors, window_tokens=512):
    result = frozen_analyze_events([], None, window_tokens)
    result["counter_errors"] = list(dict.fromkeys(errors))
    result["strict_validation"] = "failed"
    result["final_usage_reconciled"] = False
    return result


def valid_rate(rate):
    if not isinstance(rate, dict) or not rate.get("available"):
        return False
    required = ("start_s", "end_s", "duration_s", "tokens_per_second")
    return (all(finite_number(rate.get(key)) for key in required)
            and rate["start_s"] >= 0 and rate["end_s"] > rate["start_s"]
            and rate["duration_s"] > 0 and rate["tokens_per_second"] > 0
            and valid_count(rate.get("observed_tokens")) and rate["observed_tokens"] > 0
            and math.isclose(rate["duration_s"], rate["end_s"] - rate["start_s"], rel_tol=1e-8, abs_tol=1e-9)
            and math.isclose(rate["tokens_per_second"], rate["observed_tokens"] / rate["duration_s"], rel_tol=1e-8, abs_tol=1e-9))


def analyze_events(records, final_completion_tokens=None, window_tokens=512, max_completion_tokens=MAX_SAFE_COUNT):
    errors, last_time, last_usage_count = [], -1, None
    if not valid_count(final_completion_tokens, max_completion_tokens):
        errors.append("Final completion_tokens must be a bounded nonnegative integer; missing/invalid usage cannot be inferred")
    if type(window_tokens) is not int or window_tokens < 1:
        return unavailable(["Window target must be a positive integer"])
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            errors.append(f"Stream row {index} is not an object")
            continue
        elapsed, event = record.get("elapsed_s"), record.get("event")
        if not finite_number(elapsed) or elapsed < 0 or elapsed < last_time:
            errors.append("SSE timestamps must be finite, nonnegative and monotonic")
        else:
            last_time = elapsed
        if not isinstance(event, dict) or not isinstance(event.get("choices", []), list):
            errors.append("Malformed SSE event or choices")
            continue
        semantic = False
        for choice in event.get("choices", []):
            if not isinstance(choice, dict) or not isinstance(choice.get("delta") or {}, dict):
                errors.append("Malformed completion choice/delta")
                continue
            if choice.get("index", 0) != 0:
                errors.append("Only one completion choice is supported")
            delta = choice.get("delta") or {}
            semantic = semantic or bool(delta.get("reasoning_content") or delta.get("reasoning") or delta.get("content") or delta.get("tool_calls"))
        usage = event.get("usage")
        if usage is None:
            if semantic:
                errors.append("Semantic output event is missing continuous cumulative usage")
            continue
        if not isinstance(usage, dict) or not valid_count(usage.get("completion_tokens"), max_completion_tokens):
            errors.append("Every supplied usage object must contain a bounded integer completion_tokens")
            last_usage_count = None
            continue
        last_usage_count = usage["completion_tokens"]
    if last_usage_count is None or last_usage_count != final_completion_tokens:
        errors.append("Final completion usage is missing or does not reconcile with the last supplied usage")
    if errors:
        return unavailable(errors, window_tokens)
    try:
        result = frozen_analyze_events(records, final_completion_tokens, window_tokens)
    except (OverflowError, ValueError, TypeError, KeyError, ZeroDivisionError) as error:
        return unavailable(["Controlled phase analysis failure: " + type(error).__name__], window_tokens)
    errors = list(result["counter_errors"])
    for name in ("post_first_burst", "reasoning_inner"):
        rate = result[name]
        if rate.get("available") and not valid_rate(rate):
            errors.append("Nonfinite or inconsistent phase measurement: " + name)
        if rate.get("fixed_window_complete"):
            if (not finite_number(rate.get("fixed_window_s")) or rate["fixed_window_s"] <= 0
                    or not finite_number(rate.get("fixed_window_tps")) or rate["fixed_window_tps"] <= 0
                    or not valid_count(rate.get("fixed_window_actual_tokens"))):
                errors.append("Invalid fixed-window measurement: " + name)
    if errors:
        return unavailable(errors, window_tokens)
    result["strict_validation"] = "passed"
    result["final_usage_reconciled"] = True
    return result


def analyze_stream(path, final_completion_tokens=None, window_tokens=512, max_completion_tokens=MAX_SAFE_COUNT):
    try:
        records = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError, TypeError) as error:
        return unavailable(["Raw stream unavailable: " + type(error).__name__], window_tokens)
    return analyze_events(records, final_completion_tokens, window_tokens, max_completion_tokens)
