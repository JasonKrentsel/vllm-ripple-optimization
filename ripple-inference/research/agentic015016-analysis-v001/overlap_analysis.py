"""Descriptive c2 overlap windows from saved SSE; no interpolation or inference."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def points(records, phase):
    """Same deduplication and first-reasoning boundaries as frozen speed v1."""
    counters, first_reasoning, first_other = {}, None, None
    for row in records:
        event, elapsed = row["event"], row["elapsed_s"]
        tags, role_only = set(), False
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
        if "reasoning" in tags and first_reasoning is None:
            first_reasoning = elapsed
        if first_reasoning is not None and tags - {"reasoning"} and first_other is None:
            first_other = elapsed
        count = (event.get("usage") or {}).get("completion_tokens")
        if role_only or type(count) is not int or count <= 0:
            continue
        point = counters.setdefault(count, {"count": count, "time": elapsed, "tags": set(), "reasoning_time": None})
        point["tags"].update(tags)
        if "reasoning" in tags and point["reasoning_time"] is None:
            point["reasoning_time"] = elapsed
    if phase == "post_first_burst":
        return [{"count": item["count"], "time": item["time"]} for item in counters.values()]
    pure = [{"count": item["count"], "time": item["reasoning_time"]} for item in counters.values()
            if item["tags"] == {"reasoning"} and item["reasoning_time"] is not None
            and (first_other is None or item["reasoning_time"] < first_other)]
    pure.sort(key=lambda point: point["time"])
    return pure[1:-1] if len(pure) >= 4 else []


def inside_window(observed, wall_start, begin, end):
    selected = [point for point in observed if begin < wall_start + point["time"] < end]
    result = {"available": False, "points_strictly_inside": len(selected), "interpolated": False}
    if len(selected) < 2:
        return result
    first, last = selected[0], selected[-1]
    count, seconds = last["count"] - first["count"], last["time"] - first["time"]
    if count <= 0 or seconds <= 0:
        return result
    result.update(available=True, observed_tokens=count, duration_s=seconds, tokens_per_second=count / seconds,
                  first_count=first["count"], last_count=last["count"], actual_start_unix=wall_start + first["time"], actual_end_unix=wall_start + last["time"],
                  fraction_of_shared_window_timed=seconds / (end - begin))
    return result


def measure_pair(stage, strict):
    summary = read(stage / "summary.json")
    group = summary["groups"][0]
    responses, validated, streams, raw_hashes = [], [], [], {}
    for lane in (0, 1):
        root = stage / group["id"] / ("request_" + str(lane))
        request, response = read(root / "request.json"), read(root / "response.json")
        records = [json.loads(line) for line in (root / "stream.jsonl").read_text().splitlines() if line]
        checked = strict.analyze_events(records, response["metrics"]["usage"]["completion_tokens"], 512, request["max_tokens"])
        if checked["counter_errors"] or checked.get("final_usage_reconciled") is not True:
            raise ValueError("Strict raw-stream accounting failed")
        responses.append(response); validated.append(checked); streams.append(records)
        raw_hashes.update({str(root / name): sha(root / name) for name in ("request.json", "response.json", "stream.jsonl")})
    result = {"category": group["category"], "context": group["context"], "completion_tokens": [r["metrics"]["completion_tokens"] for r in responses],
              "phases": {}, "raw_source_sha256": raw_hashes}
    for phase in ("post_first_burst", "reasoning_inner"):
        rates = [checked[phase] for checked in validated]
        if not all(strict.valid_rate(rate) for rate in rates):
            result["phases"][phase] = {"available": False}
            continue
        starts = [response["metrics"]["wall_started_unix"] for response in responses]
        observed = [points(records, phase) for records in streams]
        for rate, selected in zip(rates, observed):
            if (not selected or selected[0]["count"] != rate["first_count"] or selected[-1]["count"] != rate["last_count"]
                    or not math.isclose(selected[0]["time"], rate["start_s"], rel_tol=1e-12)
                    or not math.isclose(selected[-1]["time"], rate["end_s"], rel_tol=1e-12)):
                raise ValueError("Selected raw points differ from frozen phase boundaries")
        intervals = [(start + rate["start_s"], start + rate["end_s"]) for start, rate in zip(starts, rates)]
        begin, end = max(a for a, _ in intervals), min(b for _, b in intervals)
        overlap = max(0, end - begin)
        union = strict.union_seconds(intervals)
        token_counts = [rate["observed_tokens"] for rate in rates]
        result["phases"][phase] = {"available": True, "lane_full_phase_tps": [rate["tokens_per_second"] for rate in rates],
              "lane_observed_tokens": token_counts, "observed_token_imbalance_fraction": abs(token_counts[0]-token_counts[1]) / sum(token_counts),
              "both_span_seconds": overlap, "union_span_seconds": union, "both_fraction_of_union": overlap / union,
              "one_span_seconds": union - overlap,
              "one_span_lead_seconds": begin - min(a for a, _ in intervals) if overlap > 0 else None,
              "one_span_tail_seconds": max(b for _, b in intervals) - end if overlap > 0 else None,
              "lane_inside_shared_window": [inside_window(selected, start, begin, end) for selected, start in zip(observed, starts)] if overlap > 0 else [],
              "whole_phase_aggregate_tps": sum(token_counts) / union}
    return result


def main():
    source = HERE / "matrix-full015-016/report.json"
    matrix = read(source)
    strict_dir = WORKSPACE / "outputs/benchmark-design/bench-v3-r2"
    expected = {"stream_speed.py": "50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd", "stream_speed_v1.py": "be671e9d2c2104ef93bfea5153e767887414ccde40f2dc2451920f2c14de3ce4"}
    for name, value in expected.items():
        if sha(strict_dir / name) != value:
            raise ValueError("Frozen strict source changed")
    sys.path.insert(0, str(strict_dir))
    spec = importlib.util.spec_from_file_location("overlap_strict", strict_dir / "stream_speed.py")
    strict = importlib.util.module_from_spec(spec); spec.loader.exec_module(strict)
    rows = []
    for pair in matrix["comparisons"]:
        if pair["repeat_bucket"] != "." or not pair["qualified"] or not pair["stage"].endswith("c2"):
            continue
        sides = [next(row for row in run["stages"] if row["repeat_bucket"] == "." and row["stage"] == pair["stage"] and row["output_cap"] == pair["output_cap"]) for run in matrix["runs"]]
        rows.append({"stage": pair["stage"], "primary_phase": sides[0]["requests"][0]["primary_phase"],
                     "015": measure_pair(Path(sides[0]["directory"]), strict), "016": measure_pair(Path(sides[1]["directory"]), strict)})
    result = {"analysis_sha256": sha(Path(__file__)), "source_matrix_sha256": sha(source), "rows": rows,
              "definition": "Descriptive client SSE intervals only. Shared-window counts use first/last actual cumulative observations strictly inside the intersection; no time/token interpolation. Existing frozen reasoning boundaries and mixed-burst exclusion are retained.",
              "limitations": "Does not replace whole-block/aggregate metrics, prove steady-state throughput, isolate kernel causes, or attribute whole-request acceptance to a phase. One-span periods include leading prefill asymmetry and ending output-length imbalance; an observed span can contain scheduling stalls."}
    (HERE / "C2-OVERLAP-015-016.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    lines = ["# C2 overlap addendum", "", result["definition"], "", "| Stage / primary phase |Run|Output tokens|Both spans s / union s|Both fraction|One-span lead / tail s|Lane TPS inside common overlap|", "|---|---|---|---:|---:|---:|---|"]
    for row in rows:
        for side in ("015", "016"):
            data = row[side]; phase = data["phases"][row["primary_phase"]]
            rates = "/".join(f"{item['tokens_per_second']:.2f}" if item["available"] else "unavailable" for item in phase["lane_inside_shared_window"])
            lines.append(f"|{row['stage']} / {row['primary_phase']}|{side}|{'/'.join(map(str,data['completion_tokens']))}|{phase['both_span_seconds']:.3f}/{phase['union_span_seconds']:.3f}|{100*phase['both_fraction_of_union']:.1f}%|{phase['one_span_lead_seconds']:.3f}/{phase['one_span_tail_seconds']:.3f}|{rates}|")
    lines += ["", result["limitations"], "", "Both all-output and reasoning-only phase views are retained in JSON, including the exact observed token deltas, measured interval coverage and hashes. Rates inside a shared interval can cover slightly different endpoint observations for each lane; no artificial synchronization or interpolation was added. Whole-output length and generation path can differ between 015 and 016 despite identical inputs."]
    (HERE / "C2-OVERLAP-015-016.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"c2_pairs": len(rows), "raw_streams_validated": len(rows)*4}))


if __name__ == "__main__":
    main()
