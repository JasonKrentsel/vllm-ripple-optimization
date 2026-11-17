"""Exercise the collector CLI with runtime manifests and exact deployed bytes."""

import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
COLLECTOR = HERE.parents[1] / "scripts/hash_run_inputs.py"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.run = self.root / "runs/test-run"
        self.run.mkdir(parents=True)
        for name in ("test-run.json", "serve_guarded.py", "run_authenticated.py",
                     "models.lock.json"):
            (self.root / name).write_bytes(b"{}\r\n")
        (self.root / "hash_run_inputs.py").write_bytes(COLLECTOR.read_bytes())
        self.docs = {
            "matrix-plan-002/README.md": b"old plan\r\n",
            "matrix-plan-003/README.md": b"new plan\n",
            "heldout-long-quality-v001/README.md": b"held-out\r\n",
        }
        (self.root / "dependency.csv").write_bytes(b"value\r\n1\r\n")
        for name, body in self.docs.items():
            path = self.root / name
            path.parent.mkdir()
            path.write_bytes(body)
            heldout = name.startswith("heldout")
            lock = {
                "root_source_sha256" if heldout else
                "source_hashes_by_deployed_relative_path": {
                    "dependency.csv": sha((self.root / "dependency.csv").read_bytes())},
                "package_sha256" if heldout else "package_file_sha256": {
                    "README.md": sha(body)},
            }
            filename = "source-lock.json" if heldout else "source-manifest.json"
            (path.parent / filename).write_text(json.dumps(lock), encoding="utf-8")

    def invoke(self):
        return subprocess.run(
            [sys.executable, "-B", str(COLLECTOR), "--root", str(self.root),
             "--run-id", "test-run", "--source-commit", "1" * 40],
            capture_output=True, text=True, check=False)

    def assert_refused_without_snapshot(self):
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertFalse(list(self.run.glob("inputs-*")))

    def test_manifest_only_readmes_and_non_glob_dependency_are_byte_exact(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.run / "inputs-manifest.json").read_text())
        raw = (self.run / "inputs-snapshot.tar").read_bytes()
        self.assertEqual(sha(raw), manifest["source_snapshot"]["sha256"])
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            members = {m.name: archive.extractfile(m).read()
                       for m in archive.getmembers()}
        for name, body in self.docs.items():
            self.assertEqual(members[name], body)
        self.assertEqual(members["dependency.csv"], b"value\r\n1\r\n")
        for item in manifest["files"]:
            self.assertEqual(sha(members[item["path"]]), item["sha256"])
        self.assertEqual(len(manifest["runtime_dependency_checks"]), 3)
        before = {p.name: p.read_bytes() for p in self.run.iterdir()}
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.run.iterdir()})

    def test_missing_runtime_readme_refuses_before_writing(self):
        (self.root / "matrix-plan-003/README.md").unlink()
        self.assert_refused_without_snapshot()

    def test_isolated_context_lock_closes_non_glob_dependency(self):
        package = self.root / 'context-sweep-v001/context-matrix-v001'
        package.mkdir(parents=True)
        data = b'isolated context bytes\r\n'
        (package.parent / 'dependency.csv').write_bytes(data)
        lock = package / 'source-lock.json'
        lock.write_text(json.dumps({'files': {'dependency.csv': sha(data)}}))
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        with tarfile.open(self.run / 'inputs-snapshot.tar') as archive:
            self.assertEqual(archive.extractfile('context-sweep-v001/dependency.csv').read(), data)

    def test_changed_isolated_context_dependency_refuses(self):
        package = self.root / 'context-sweep-v001/context-matrix-v001'
        package.mkdir(parents=True)
        (package.parent / 'dependency.csv').write_bytes(b'changed')
        (package / 'source-lock.json').write_text(json.dumps({'files': {'dependency.csv': sha(b'original')}}))
        self.assert_refused_without_snapshot()

    def test_wrong_readme_bytes_refuse_before_writing(self):
        (self.root / "matrix-plan-003/README.md").write_bytes(b"changed\n")
        self.assert_refused_without_snapshot()

    def test_missing_lock_in_deployed_package_refuses(self):
        (self.root / "heldout-long-quality-v001/source-lock.json").unlink()
        self.assert_refused_without_snapshot()

    def test_traversal_reference_refuses(self):
        path = self.root / "matrix-plan-003/source-manifest.json"
        data = json.loads(path.read_text())
        data["package_file_sha256"] = {"../dependency.csv": "0" * 64}
        path.write_text(json.dumps(data))
        self.assert_refused_without_snapshot()

    def test_invalid_expected_hash_refuses(self):
        path = self.root / "matrix-plan-003/source-manifest.json"
        data = json.loads(path.read_text())
        data["package_file_sha256"]["README.md"] = "not-a-sha"
        path.write_text(json.dumps(data))
        self.assert_refused_without_snapshot()


if __name__ == "__main__":
    unittest.main(verbosity=2)
