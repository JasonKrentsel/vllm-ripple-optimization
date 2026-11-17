"""Offline paired semantic revalidation; never changes archived benchmark gates."""
import argparse
import ast
import hashlib
import json
import platform
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
OLD_SHA = "926c0005ddb10a973a47c73623e9eb67b925aaa1d107dfc35322d18918012959"
NEW_SHA = "fba76a2b81dd420d5317861be69c8d966f787f5891520e3b46213a4b894cf22c"
FIXTURES_SHA = "bd4dc07b2d32478c01062ea1fec286b42b16148bfd56e941767a6439941046d7"
SPEED_FUNCTIONS = {"window_sums", "balances", "lru_misses", "reconcile"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def dump(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def check_workers():
    for name, expected in [("tool_worker_original.py", OLD_SHA), ("tool_worker.py", NEW_SHA)]:
        if sha(HERE / name) != expected:
            raise ValueError("Worker bytes differ from reviewed version: " + name)
    original = (HERE / "tool_worker_original.py").read_bytes()
    if original.replace(b"ast.For, ast.If,", b"ast.For, ast.While, ast.If,") != (HERE / "tool_worker.py").read_bytes():
        raise ValueError("Worker change is not the single allowed ast.While addition")


def invoke(worker, spec, code, timeout=10):
    """Execute only in an isolated child with the existing parent timeout."""
    started = time.monotonic()
    command = [sys.executable, "-I", "-S", str(Path(worker).resolve()),
               str(Path(spec).resolve()), str(Path(code).resolve())]
    try:
        child = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=timeout, cwd=Path(code).parent)
    except subprocess.TimeoutExpired:
        return {"pass": False, "status": "timeout", "timeout_s": timeout,
                "elapsed_s": time.monotonic() - started,
                "note": "subprocess.run killed and waited for the isolated child"}
    try:
        result = json.loads(child.stdout)
        if not isinstance(result, dict) or type(result.get("pass")) is not bool:
            raise ValueError("Worker result must include a Boolean pass")
    except (ValueError, TypeError):
        return {"pass": False, "status": "worker_error", "returncode": child.returncode,
                "stdout": child.stdout[:4000], "stderr": child.stderr[:4000],
                "elapsed_s": time.monotonic() - started}
    passed = child.returncode == 0 and result["pass"] is True
    return {"pass": passed, "status": "pass" if passed else "fail", "returncode": child.returncode,
            "result": result, "stderr": child.stderr[:4000], "elapsed_s": time.monotonic() - started}


def source_from_response(response):
    source = (response["message"].get("content") or "").strip()
    if source.startswith("```python\n") and source.endswith("```"):
        source = source[len("```python\n"):-3].strip()
    return source


def inventory(roots):
    """Deduplicate identical archive mirrors; retain conflicting copies as an error."""
    found = {}
    for root in roots:
        root = Path(root).resolve()
        if not root.is_dir():
            raise ValueError("Archive root is missing: " + str(root))
        candidates = [(code, "speed") for code in sorted(root.rglob("generated_module.py"))]
        for result in sorted(root.rglob("task-result.json")):
            data = load(result)
            if data.get("category") != "coding":
                continue
            sources = list((result.parent / "repository").glob("*.py"))
            # Missing/ambiguous code is kept explicitly, never silently counted as passing.
            candidates.append((sources[0] if len(sources) == 1 else result.parent / "MISSING_OR_AMBIGUOUS.py", "agentic_final"))
        for code, kind in candidates:
            relative = code.relative_to(root)
            if len(relative.parts) < 2:
                raise ValueError("Use a results directory containing named run subdirectories")
            key = relative.as_posix()
            evidence_dir = code.parent if kind == "speed" else code.parent.parent
            specs = sorted(evidence_dir.glob("*-tests.json")) if kind == "speed" else [evidence_dir / "test-spec.json"]
            evidence = [code, *specs]
            if kind == "speed":
                evidence += [code.parent / "response.json", code.parent.parent / "summary.json"]
            else:
                evidence += [evidence_dir / "task-result.json"]
            identity = {str(path.relative_to(root)): sha(path) if path.is_file() else None for path in evidence}
            if key in found:
                if found[key]["identity"] != identity:
                    raise ValueError("Conflicting archive mirrors: " + key)
                found[key]["archive_mirrors"].append(str(root))
                continue
            found[key] = {"key": key, "kind": kind, "code": code, "specs": specs,
                          "evidence_dir": evidence_dir, "identity": identity,
                          "archive_mirrors": [str(root)]}
    return list(found.values())


def validate_item(item, fixture_map):
    row = {key: item[key] for key in ("key", "kind", "identity", "archive_mirrors")}
    row.update({"original_saved_gate": None, "new_semantic_gate": False,
                "performance_qualification_changed": False,
                "note": "Semantic final-code evaluation only; original task/stream/cache/memory gates remain separate."})
    try:
        code = item["code"]
        source = code.read_text(encoding="utf-8")
        tree = ast.parse(source)
        row["while_nodes"] = sum(isinstance(node, ast.While) for node in ast.walk(tree))
        if item["kind"] == "speed":
            response_path = code.parent / "response.json"
            response = load(response_path)
            if source != source_from_response(response):
                raise ValueError("Generated module differs from saved response extraction")
            summary = load(code.parent.parent / "summary.json")
            lane = int(code.parent.name.split("_")[-1])
            matched = [entry for entry in summary["requests"] if entry["lane"] == lane]
            if len(matched) != 1:
                raise ValueError("Cannot bind unique lane quality")
            row["original_saved_gate"] = matched[0]["quality"]
            metrics = response["metrics"]
            row["natural_transport_gate"] = (metrics.get("saw_done") is True and not metrics.get("error")
                                             and metrics.get("finish_reason") == "stop")
            if len(item["specs"]) != 4:
                raise ValueError("Speed fixture must have four archived specifications")
        else:
            task = load(item["evidence_dir"] / "task-result.json")
            row["original_saved_gate"] = {"pass": task["pass"], "final_tests": task.get("final_tests"),
                                           "final_answer_received": task.get("final_answer_received")}
            row["natural_transport_gate"] = None
            writes = [call for call in task.get("tools_executed", []) if call.get("name") == "write_file"]
            if writes:
                args = json.loads(writes[-1]["arguments"])
                if args.get("content") != source:
                    raise ValueError("Final repository file differs from last saved tool write")
            row["trajectory_replayed"] = False
        checks = []
        total = 0
        for spec in item["specs"]:
            data = load(spec)
            fixture = {key: data[key] for key in ("function", "cases", "forbid_mutation")}
            candidates = fixture_map.get(data["function"], [])
            if canonical(fixture) not in candidates:
                raise ValueError("Archived specification differs from frozen expanded fixtures")
            total += len(data["cases"])
            checks.append({"function": data["function"], "spec_sha256": sha(spec), "cases": len(data["cases"]),
                           "old": invoke(HERE / "tool_worker_original.py", spec, code),
                           "new": invoke(HERE / "tool_worker.py", spec, code)})
        if item["kind"] == "speed" and (total != 80 or {check["function"] for check in checks} != SPEED_FUNCTIONS):
            raise ValueError("Expected all four distinct functions in the identical 80-case speed test set")
        row.update({"case_count": total, "checks": checks, "specifications_match_frozen_fixtures": True,
                    "old_replayed_semantic_gate": all(check["old"]["pass"] for check in checks),
                    "new_semantic_gate": all(check["new"]["pass"] for check in checks), "status": "evaluated"})
        row["coverage_gap_resolved"] = (row["while_nodes"] > 0 and not row["old_replayed_semantic_gate"]
                                         and row["new_semantic_gate"])
    except (OSError, ValueError, TypeError, KeyError, IndexError, SyntaxError) as error:
        row.update({"status": "unavailable", "error": type(error).__name__ + ": " + str(error),
                    "new_semantic_gate": False})
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, action="append", required=True)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    check_workers()
    if args.output.exists():
        raise ValueError("Output must be a fresh directory; do not overwrite revalidation")
    if sha(args.fixtures) != FIXTURES_SHA:
        raise ValueError("Expanded fixture bytes differ from the frozen shared test set")
    fixtures = load(args.fixtures)
    fixture_map = {}
    for task in fixtures:
        if task.get("category") == "coding":
            definition = {key: task[key] for key in ("function", "cases", "forbid_mutation")}
            fixture_map.setdefault(task["function"], []).append(canonical(definition))
    items = inventory(args.archive_root)
    args.output.mkdir(parents=True)
    rows = []
    for index, item in enumerate(items):
        row = validate_item(item, fixture_map)
        rows.append(row)
        dump(args.output / (f"item-{index:03d}.json"), row)
    report = {"schema_version": 1, "old_worker_sha256": OLD_SHA, "new_worker_sha256": NEW_SHA,
              "reader_sha256": sha(__file__), "fixtures_sha256": sha(args.fixtures),
              "python": sys.version, "platform": platform.platform(),
              "resource_note": "Linux worker RLIMIT_CPU=3s, AS=512MiB; all platforms isolated child and parent10s timeout. Windows lacks Linux resource limits.",
              "archive_roots": [str(path.resolve()) for path in args.archive_root],
              "item_count": len(rows), "evaluated": sum(row["status"] == "evaluated" for row in rows),
              "unavailable": sum(row["status"] == "unavailable" for row in rows),
              "new_semantic_pass_count": sum(row["new_semantic_gate"] for row in rows),
              "coverage_gap_resolved_count": sum(row.get("coverage_gap_resolved", False) for row in rows),
              "items": rows, "changes_original_benchmark_gates": False}
    dump(args.output / "revalidation.json", report)
    print(json.dumps({key: report[key] for key in ("item_count", "evaluated", "unavailable", "new_semantic_pass_count", "coverage_gap_resolved_count")}))


if __name__ == "__main__":
    main()
