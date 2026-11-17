"""Meaningful runtime tests through the same isolated worker CLI as benchmarks."""
import json
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

from revalidate import HERE, check_workers, invoke


class WorkerTests(unittest.TestCase):
    def run_code(self, source, cases, function="solve", mutation=False, old=False, timeout=10):
        with tempfile.TemporaryDirectory(dir=HERE) as directory:
            root = Path(directory)
            (root / "code.py").write_text(source, encoding="utf-8")
            (root / "spec.json").write_text(json.dumps({"function": function, "cases": cases,
                                                        "forbid_mutation": mutation}), encoding="utf-8")
            return invoke(HERE / ("tool_worker_original.py" if old else "tool_worker.py"),
                          root / "spec.json", root / "code.py", timeout)

    def test_only_allowed_delta(self):
        check_workers()

    def test_finite_while(self):
        source = "def solve(n):\n    i = 0\n    total = 0\n    while i < n:\n        total += i\n        i += 1\n    return total\n"
        cases = [{"args": [value], "expected": value * (value - 1) // 2} for value in (0, 1, 7, 1000)]
        self.assertTrue(self.run_code(source, cases)["pass"])
        old = self.run_code(source, cases, old=True)
        self.assertFalse(old["pass"])
        self.assertIn("Unsupported exercise syntax: While", old["result"]["error"])

    def test_while_else_break_continue(self):
        source = """def solve(n):
    i = 0
    answer = []
    while i < n:
        i += 1
        if i == 5:
            break
        if i % 2 == 0:
            continue
        answer = answer + [i]
    else:
        answer = answer + [99]
    return answer
"""
        cases = [{"args": [0], "expected": [99]}, {"args": [4], "expected": [1, 3, 99]},
                 {"args": [9], "expected": [1, 3]}]
        self.assertTrue(self.run_code(source, cases)["pass"])

    def test_infinite_while_is_killed(self):
        result = self.run_code("def solve():\n    while True:\n        pass\n", [{"args": [], "expected": None}], timeout=0.4)
        self.assertFalse(result["pass"])
        self.assertEqual(result["status"], "timeout")
        self.assertLess(result["elapsed_s"], 3)

    def test_infinite_for_already_bounded(self):
        source = "def solve():\n    for i in range(999999999999):\n        pass\n"
        for old in (True, False):
            result = self.run_code(source, [{"args": [], "expected": None}], old=old, timeout=0.4)
            self.assertEqual(result["status"], "timeout")

    def test_mutation_still_rejected(self):
        result = self.run_code("def solve(xs):\n    while len(xs) > 0:\n        xs[0] = 8\n        break\n    return xs\n",
                               [{"args": [[1]], "expected": [8]}], mutation=True)
        self.assertFalse(result["pass"])
        self.assertTrue(result["result"]["cases"][0]["mutated_input"])

    def test_forbidden_syntax_remains_rejected(self):
        examples = ["import os\ndef solve():\n    return 1\n", "def solve():\n    return (1).__class__\n",
                    "@str\ndef solve():\n    return 1\n", "x = 2\ndef solve():\n    return x\n",
                    "def solve():\n    return open('anything')\n"]
        for source in examples:
            with self.subTest(source=source.splitlines()[0]):
                result = self.run_code(source, [{"args": [], "expected": 1}])
                self.assertFalse(result["pass"])
                self.assertIn("error", result["result"])

    def test_wrong_output_still_fails(self):
        self.assertFalse(self.run_code("def solve(n):\n    while n > 0:\n        return 4\n    return 0\n",
                                       [{"args": [5], "expected": 5}])["pass"])

    def test_versioned_harness_routes_to_own_worker(self):
        base = HERE.parents[1]
        sys.path.insert(0, str(base / "bench-v3-r3-while"))
        try:
            for name, expected in (("bench-v3-r2", False), ("bench-v3-r3-while", True)):
                spec = importlib.util.spec_from_file_location("routing_" + name.replace("-", "_"), base / name / "ripple_bench.py")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                with tempfile.TemporaryDirectory(dir=HERE) as directory:
                    root = Path(directory)
                    (root / "solve.py").write_text("def solve(n):\n    while n > 0:\n        return n\n    return 0\n", encoding="utf-8")
                    task = {"filename": "solve.py", "function": "solve", "cases": [{"args": [7], "expected": 7}], "forbid_mutation": True}
                    result = module.run_code_tests(task, root, root)
                    self.assertEqual(result["pass"], expected)
        finally:
            sys.path.pop(0)


if __name__ == "__main__":
    unittest.main()
