"""Rebind replay payloads and capacity final usage; retain accounting limits."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    source = REPO / "bench-v3-r2/stream_speed.py"
    assert sha(source) == "50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd"
    sys.path.insert(0, str(source.parent))
    spec = importlib.util.spec_from_file_location("extra_strict", source)
    strict = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(strict)
    analysis = read(HERE / "analysis.json")
    cold = next(row for row in analysis["stages"] if row["condition"] == "cold")
    warm = next(row for row in analysis["stages"] if row["condition"] == "warm")
    result = {"analysis_sha256": sha(HERE / "analysis.json"), "audit_sha256": sha(Path(__file__)), "runs": []}
    for index, root_text in enumerate(analysis["runs"]):
        root = Path(root_text)
        replay_identity = [a["request"] == b["request"] for a, b in zip(cold["sides"][index]["hashes"], warm["sides"][index]["hashes"])]
        assert replay_identity == [True, True]
        lanes, hashes = [], []
        cap_summary = read(root / "capacity/summary.json")
        for lane in (0, 1):
            folder = root / "capacity" / ("request_" + str(lane))
            request = read(folder / "request.json")
            response = read(folder / "response.json")
            usage = response["metrics"]["usage"]
            checked = strict.analyze_stream(folder / "stream.jsonl", usage["completion_tokens"], 512, request["max_tokens"])
            # Capacity uses the older final-usage-only harness, not continuous
            # speed counters. Do not turn absent per-burst accounting into a pass.
            events = [json.loads(line)["event"] for line in (folder / "stream.jsonl").read_text().splitlines() if line]
            raw_usage = [event["usage"] for event in events if event.get("usage")]
            assert raw_usage == [usage]
            assert usage["prompt_tokens"] + usage["completion_tokens"] <= 131072
            assert usage["completion_tokens"] == request["max_tokens"] == request["min_tokens"] == 2048
            assert request["ignore_eos"] is True
            assert usage == cap_summary["request_metrics"][lane]["usage"]
            message_hash = hashlib.sha256(json.dumps(request["messages"], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            hashes.append(message_hash)
            lanes.append({"lane": lane, "actual_messages_sha256": message_hash,
                          "artifacts_sha256": {name: sha(folder / name) for name in ("request.json", "response.json", "stream.jsonl")},
                          "usage": usage, "strict_counter_errors": checked["counter_errors"], "strict_usage_reconciled": checked["final_usage_reconciled"],
                          "raw_final_usage_matches_response_and_summary": True,
                          "forced_length": True, "context_within131072": True})
        assert hashes[0] != hashes[1]
        result["runs"].append({"run": root.name, "exact_cold_warm_payload_identity": replay_identity, "distinct_capacity_messages": True,
                               "capacity_lanes": lanes, "qualification_limit": "Forced2048 capacity is not natural quality. Final SSE usage matches saved response/summary; continuous per-burst accounting is absent and is not claimed. Stored retrieval-answer check is false and remains false."})
    (HERE / "extra-audit.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"exact_cold_warm_payloads": True, "capacity_final_usage_rebound": 4, "distinct_capacity_messages": True, "capacity_continuous_accounting_available": False}))


if __name__ == "__main__":
    main()
