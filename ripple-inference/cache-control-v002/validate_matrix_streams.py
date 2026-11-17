"""Offline strict accounting gate; does not edit frozen benchmark results."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
PINNED = {
    "stream_speed.py": "50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd",
    "stream_speed_v1.py": "be671e9d2c2104ef93bfea5153e767887414ccde40f2dc2451920f2c14de3ce4",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage-dir", required=True)
    parser.add_argument("--strict-dir", default="/workspace/ripple-opt/bench-v3-r2")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root, strict, out = Path(args.stage_dir), Path(args.strict_dir), Path(args.output)
    if out.exists():
        raise ValueError("Use a fresh output path")
    for name, expected in PINNED.items():
        if sha(strict / name) != expected:
            raise ValueError("Strict analyzer hash differs: " + name)
    sys.path.insert(0, str(strict.resolve()))
    spec = importlib.util.spec_from_file_location("reviewed_strict_stream", strict / "stream_speed.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    summary = json.loads((root / "summary.json").read_text())
    groups, sources = [], {str(root / "summary.json"): sha(root / "summary.json")}
    for group in summary["groups"]:
        checked = []
        phase = "reasoning_inner" if group["category"] == "reasoning" else "post_first_burst"
        for item in group["requests"]:
            directory = root / group["id"] / ("request_" + str(item["lane"]))
            request = json.loads((directory / "request.json").read_text())
            response = json.loads((directory / "response.json").read_text())
            metrics = response["metrics"]
            usage = metrics.get("usage")
            final_count = usage.get("completion_tokens") if isinstance(usage, dict) else None
            checked_stream = module.analyze_stream(directory / "stream.jsonl", final_count, 512, request["max_tokens"])
            errors = list(checked_stream["counter_errors"])
            if metrics.get("completion_tokens") != final_count:
                errors.append("Normalized completion count differs from final usage")
            selected = checked_stream[phase]
            rate, recorded = selected.get("tokens_per_second"), item.get("primary_phase_tps")
            if not (type(rate) in (int, float) and math.isfinite(rate) and rate > 0 and
                    type(recorded) in (int, float) and math.isfinite(recorded) and math.isclose(rate, recorded, rel_tol=1e-9)):
                errors.append("Strict primary rate unavailable or differs from recorded primary rate")
            eligible = (not errors and checked_stream.get("final_usage_reconciled") is True and
                        item.get("speed_eligible_before_memory_gate") is True and item["quality"].get("pass") is True and
                        selected.get("available") is True and selected.get("fixed_window_complete") is True)
            checked.append({"lane": item["lane"], "task_id": item["task_id"], "quality": item["quality"],
                            "strict_accounting_eligible": eligible, "errors": errors, "phase": phase,
                            "measured_phase": selected, "final_usage_reconciled": checked_stream.get("final_usage_reconciled")})
            for name in ("request.json", "response.json", "stream.jsonl"):
                sources[str(directory / name)] = sha(directory / name)
        eligible = (group.get("speed_ranking_eligible") is True and len(checked) == group["concurrency"] and
                    all(row["strict_accounting_eligible"] for row in checked))
        groups.append({"id": group["id"], "original_speed_ranking_eligible": group.get("speed_ranking_eligible"),
                       "strict_speed_ranking_eligible": eligible, "requests": checked})
    passed = (summary.get("memory_gate_pass") is True and len(groups) == summary["planned_groups"] == summary["completed_groups"] and
              bool(groups) and all(group["strict_speed_ranking_eligible"] for group in groups))
    result = {"pass": passed, "groups": groups, "reviewed_analyzer_hashes": PINNED, "raw_source_sha256": sources,
              "validator_sha256": sha(Path(__file__)), "memory_gate_pass": summary.get("memory_gate_pass"),
              "scope": "Additional strict stream gate only. Retains original correctness/memory/overlap gates; does not establish cache control or server equivalence."}
    out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"pass": passed, "groups": len(groups), "output": str(out)}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
