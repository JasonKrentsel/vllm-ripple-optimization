"""Read-only reconciliation of final heldout fixtures; no inference or edits."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def main():
    sources = {
        "original": (ROOT / "bench-expanded/tasks.json", "bd4dc07b2d32478c01062ea1fec286b42b16148bfd56e941767a6439941046d7"),
        "headroom_git_lf": (ROOT / "matrix-plan-003/agentic-tasks-headroom.json", "6a86b63780553f10ff10fbc33af8e4b821d35ec7a679721f68a1027ad299441f"),
        "headroom_chosen_crlf": (ROOT / "research/pod-b-width15-complete-analysis-v001/bound-agentic-tasks-headroom.json", "c3c3dcb2a8d266a63af2a97c2deb4242844fc5aff1f1b9073905d7b27d0769c6"),
    }
    records, details = {}, {}
    for name, (path, expected) in sources.items():
        assert sha(path) == expected, name
        rows = json.loads(path.read_bytes())
        records[name] = [row for row in rows if row["split"] == "heldout"]
        details[name] = {"path": str(path), "sha256": expected, "parsed_all_records_sha256": canonical(rows),
                         "parsed_heldout_records_sha256": canonical(records[name])}
    assert records["headroom_git_lf"] == records["headroom_chosen_crlf"]
    original = {row["id"]: row for row in records["original"]}
    chosen = {row["id"]: row for row in records["headroom_chosen_crlf"]}
    assert set(original) == set(chosen) and len(chosen) == 12
    rows = []
    for key, record in chosen.items():
        old = original[key]
        changed = [field for field in set(old) | set(record) if old.get(field) != record.get(field)]
        assert changed == [] if record["category"] == "coding" else changed == ["max_tokens"]
        assert {k: v for k, v in old.items() if k != "max_tokens"} == {k: v for k, v in record.items() if k != "max_tokens"}
        expected = {"general": 4096, "reasoning": 8192, "coding": None}[record["category"]]
        assert record.get("max_tokens") == expected
        rows.append({"id": key, "category": record["category"], "changed_fields": changed,
                     "original_task_cap": old.get("max_tokens"), "chosen_task_cap": expected,
                     "effective_final_cap": expected or 8192, "cap_source": "CLI per coding turn" if expected is None else "task record",
                     "original_record_sha256": canonical(old), "chosen_record_sha256": canonical(record),
                     "all_non_cap_fields_equal": True})
    report = {"audit_sha256": sha(Path(__file__)), "sources": details, "heldout_records_exactly_equal": False,
              "heldout_ids_equal": True, "all_prompts_oracles_test_cases_equal": True,
              "only_record_differences": "max_tokens for four general and four reasoning heldout records",
              "chosen_remote_path": "/workspace/ripple-opt/matrix-plan-003/agentic-tasks-headroom.json",
              "chosen_sha256": sources["headroom_chosen_crlf"][1], "coding_cli_cap": 8192,
              "max_turns": 8, "concurrency_order": [2, 1], "second_suite_is_repeat": True,
              "rows": rows, "fixture_edits": False, "inference_requests": 0}
    output = HERE / "TASK-FILE-COMPARISON.json"
    if output.exists():
        raise ValueError("Do not overwrite an earlier audit")
    output.write_bytes((json.dumps(report, indent=2) + "\n").encode())
    print(json.dumps({"heldout_ids": len(rows), "cap_differences": sum(bool(row["changed_fields"]) for row in rows), "fixture_edits": False, "inference_requests": 0}))


if __name__ == "__main__":
    main()
