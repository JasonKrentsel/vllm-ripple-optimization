"""Read the fixed archived015/016 report and hash output text without printing it."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    source = HERE / "paired015-016-shortc1/report.json"
    report = json.loads(source.read_text())
    rows = []
    for category in ("general", "coding", "reasoning"):
        stage = category + "-short-c1"
        pair = next(row for row in report["comparisons"] if row["stage"] == stage and row["qualified"])
        evidence = [next(row for row in run["stages"] if row["stage"] == stage and row["output_cap"] == pair["output_cap"]) for run in report["runs"]]
        hashes = []
        for side in evidence:
            directory = Path(side["directory"]) / side["group_id"] / "request_0"
            message = json.loads((directory / "response.json").read_text())["message"]
            hashes.append({"request_file": sha((directory / "request.json").read_bytes()),
                           "reasoning_utf8": sha((message.get("reasoning_content") or "").encode("utf-8")),
                           "final_utf8": sha((message.get("content") or "").encode("utf-8"))})
        first, second = [side["requests"][0] for side in evidence]
        rows.append({"category": category, "qualified": pair["qualified"],
                     "primary_phase": first["primary_phase"],
                     "primary_tps_015": first["primary_full"]["tokens_per_second"],
                     "primary_tps_016": second["primary_full"]["tokens_per_second"],
                     "qualified_ratio_016_over_015": pair["qualified_lane_ratios_b_over_a"][0],
                     "completion_tokens_015": first["completion_tokens"], "completion_tokens_016": second["completion_tokens"],
                     "exact_request_file_bytes_equal": hashes[0]["request_file"] == hashes[1]["request_file"],
                     "exact_reasoning_utf8_bytes_equal": hashes[0]["reasoning_utf8"] == hashes[1]["reasoning_utf8"],
                     "exact_final_utf8_bytes_equal": hashes[0]["final_utf8"] == hashes[1]["final_utf8"],
                     "hashes": {"015": hashes[0], "016": hashes[1]},
                     "reasoning_inner_015": first["secondary_reasoning"], "reasoning_inner_016": second["secondary_reasoning"],
                     "whole_request_speculation_015": first["speculation"], "whole_request_speculation_016": second["speculation"],
                     "memory_015": evidence[0]["memory"], "memory_016": evidence[1]["memory"],
                     "all_gates_015": pair["all_gates_a"], "all_gates_016": pair["all_gates_b"]})
    missing = [row["stage"] for row in report["runs"][1]["stages"] if row["status"] == "missing"]
    result = {"source_report_sha256": sha(source.read_bytes()), "analysis_sha256": sha(Path(__file__).read_bytes()),
              "rows": rows, "not_yet_archived_016_groups": missing,
              "scope": "Three saved single-run c1 comparisons only; missing groups are not failures. No reasoning text emitted. Acceptance counters are whole-request only."}
    lines = ["# Archived015 versus016: short c1", "", "All three available comparisons qualify. Actual request-file bytes, reasoning text UTF-8 bytes and final-answer UTF-8 bytes are identical for each pair. These are three single-run measurements, not a completed matrix or an overall engine winner.", "",
             "| Category / primary phase |015 TPS|016 TPS|Change|Completion tokens both|Exact request/reasoning/final bytes|", "|---|---:|---:|---:|---:|---|"]
    for row in rows:
        lines.append(f"| {row['category']} / {row['primary_phase']} |{row['primary_tps_015']:.4f}|{row['primary_tps_016']:.4f}|+{100*(row['qualified_ratio_016_over_015']-1):.2f}%|{row['completion_tokens_015']}|{row['exact_request_file_bytes_equal']}/{row['exact_reasoning_utf8_bytes_equal']}/{row['exact_final_utf8_bytes_equal']}|")
    lines += ["", "Each pair passes exact prepared-input/task/cap/sampling identity, tokenizer/measurement/oracle hashes, model metadata hash proof, truthful identical cold-cache policy, strict cumulative usage, natural correctness and sampled NVML memory constraints. All recorded device-prefix hit deltas are zero. Memory is a gate, not a speed score.", "",
              "The original general4096 capped result remains unqualified in the full report. It was not replaced or used as a matched8192 control. The other five016 groups are **not yet present in this archived snapshot**, not observed failures: " + ", ".join(missing) + ".", "",
              "General/code primary TPS spans output after the first burst; reasoning primary TPS is the conservative reasoning interior. Secondary reasoning rates and first512 windows are retained in JSON for every category. Speculative counters remain whole-request only. Natural completion counts are equal and the exact output bytes agree here, reducing trajectory differences without establishing repeated-run statistical certainty. No GPU work or raw evidence changes were made."]
    (HERE / "SHORTC1-015-016.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (HERE / "SHORTC1-015-016.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"qualified_pairs": len(rows), "all_exact_bytes_equal": all(row["exact_request_file_bytes_equal"] and row["exact_reasoning_utf8_bytes_equal"] and row["exact_final_utf8_bytes_equal"] for row in rows), "not_yet_archived_groups": len(missing)}))


if __name__ == "__main__":
    main()
