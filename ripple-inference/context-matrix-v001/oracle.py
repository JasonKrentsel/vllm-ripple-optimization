"""External semantic checker for prepared meaningful-context tasks."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from context_fixtures import code_cases, general_expected

WORKER = Path(__file__).resolve().parent.parent / "bench-v3-r3-while/tool_worker.py"
WORKER_SHA = "fba76a2b81dd420d5317861be69c8d966f787f5891520e3b46213a4b894cf22c"


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def check(task_id, answer, finish, scratch_dir=None):
    category, seed = task_id.rsplit("-", 1)
    seed = int(seed)
    if finish != "stop":
        return {"pass": False, "status": "inconclusive", "reason": "Natural output did not finish"}
    if category == "distributed_general":
        actual = json.loads(answer, object_pairs_hook=unique_object)
        expected = general_expected(seed)
        # Canonical encoding preserves strict integer-vs-Boolean distinctions.
        passed = json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)
        return {"pass": passed, "status": "pass" if passed else "fail", "expected_sha256": hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()}
    if category != "repository_coding":
        raise ValueError("Unknown task")
    if hashlib.sha256(WORKER.read_bytes()).hexdigest() != WORKER_SHA:
        raise ValueError("Versioned worker pin differs")
    source = answer.strip()
    if source.startswith("```python\n") and source.endswith("```"):
        source = source[len("```python\n"):-3].strip()
    with tempfile.TemporaryDirectory(dir=scratch_dir or Path.cwd()) as directory:
        root = Path(directory)
        (root / "code.py").write_text(source, encoding="utf-8")
        (root / "tests.json").write_text(json.dumps({"function": "invoice", "cases": code_cases(seed), "forbid_mutation": True}), encoding="utf-8")
        try:
            child = subprocess.run([sys.executable, "-I", "-S", str(WORKER), str(root / "tests.json"), str(root / "code.py")], capture_output=True, text=True, timeout=10)
            result = json.loads(child.stdout)
            passed = child.returncode == 0 and result.get("pass") is True
            cases = result.get("cases", [])
            integer_contract = len(cases) == 96 and all(
                isinstance(case.get("actual"), dict)
                and set(case["actual"]) == {"subtotal", "discount", "shipping", "total"}
                and all(type(value) is int for value in case["actual"].values())
                for case in cases
            )
            passed = passed and integer_contract
        except subprocess.TimeoutExpired:
            return {"pass": False, "status": "fail", "reason": "Isolated worker timeout"}
    return {"pass": passed, "status": "pass" if passed else "fail", "tests": result, "integer_output_contract_pass": integer_contract,
            "cases_sha256": hashlib.sha256(json.dumps(code_cases(seed), sort_keys=True).encode()).hexdigest(), "worker_sha256": WORKER_SHA}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["check"])
    parser.add_argument("task_id")
    parser.add_argument("--answer-file", required=True, type=Path)
    parser.add_argument("--finish-reason", default="stop")
    args = parser.parse_args()
    try:
        result = check(args.task_id, args.answer_file.read_text(encoding="utf-8"), args.finish_reason, args.answer_file.resolve().parent)
    except (ValueError, KeyError, TypeError, OSError) as error:
        result = {"pass": False, "status": "fail", "reason": type(error).__name__ + ": " + str(error)}
    print(json.dumps(result))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
