"""Verify the version-only controller delta and real sibling-worker selection."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
OLD_WORKER = 'fba76a2b81dd420d5317861be69c8d966f787f5891520e3b46213a4b894cf22c'
NEW_WORKER = '7b45e098ddadcf0b71ad50794331aca42be9939d70dfa4efe67b8673f5d4e011'


class VersionTests(unittest.TestCase):
    def test_controller_only_paths_and_worker_pin_change(self):
        old = (ROOT / 'final-validation-v001/run_agentic.py').read_bytes()
        self.assertEqual(hashlib.sha256(old).hexdigest(), '37c0fdcdd760ce9dcbec0921c1f460931ee150009d484ab0c019e4e945374a26')
        expected = old.replace(b'final-validation-v001', b'final-validation-v002').replace(
            b'bench-v3-r3-while', b'bench-v3-r4-isinstance').replace(OLD_WORKER.encode(), NEW_WORKER.encode())
        self.assertEqual((HERE / 'run_agentic.py').read_bytes(), expected)

    def test_harness_runtime_change_is_only_worker_builtin(self):
        old = ROOT / 'bench-v3-r3-while'; new = ROOT / 'bench-v3-r4-isinstance'
        old_files = {p.name for p in old.iterdir() if p.is_file()}
        self.assertEqual(old_files, {p.name for p in new.iterdir() if p.is_file()})
        for name in old_files - {'tool_worker.py', 'README.md', 'origin-manifest.json'}:
            self.assertEqual((old / name).read_bytes(), (new / name).read_bytes(), name)
        self.assertEqual(hashlib.sha256((new / 'tool_worker.py').read_bytes()).hexdigest(), NEW_WORKER)
        self.assertEqual((new / 'tool_worker.py').read_bytes(), (ROOT / 'research/evaluator-isinstance-v001/tool_worker.py').read_bytes())

    def test_actual_tool_route_uses_new_sibling_worker(self):
        path = ROOT / 'bench-v3-r4-isinstance/ripple_bench.py'
        sys.path.insert(0, str(path.parent))
        try:
            spec = importlib.util.spec_from_file_location('final_v4_sibling_probe', path)
            harness = importlib.util.module_from_spec(spec); spec.loader.exec_module(harness)
            with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
                root = Path(directory); repo = root / 'repo'; out = root / 'out'; repo.mkdir(); out.mkdir()
                (repo / 'exercise.py').write_text('def check(value):\n    return isinstance(value, str)\n')
                task = {'filename': 'exercise.py', 'function': 'check',
                        'cases': [{'args': ['text'], 'expected': True}, {'args': [7], 'expected': False}]}
                result = harness.run_code_tests(task, repo, out)
                self.assertTrue(result['pass'], result)
                self.assertEqual(len(result['cases']), 2)
        finally:
            sys.path.pop(0)


if __name__ == '__main__':
    unittest.main()
