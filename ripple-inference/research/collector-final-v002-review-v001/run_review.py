"""Exercise the unmodified collector CLI on an isolated released-package fixture."""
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
WORKSPACE = next(p.parent for p in HERE.parents if p.name == "outputs")
AUTHOR = WORKSPACE / "outputs/worktrees/benchmark-validation/ripple-inference"
ROOT_A = WORKSPACE / "outputs/worktrees/pod-a-prefill"
COLLECTOR = ROOT_A / "ripple-inference/scripts/hash_run_inputs.py"
MATERIALIZER = HERE.parents[1] / (
    "reproducibility/materialize-inputs-v001/materialize_run_inputs.py"
)
RELEASE = AUTHOR / "research/final-validation-release-v002/final-validation-v002.tar"
RELEASE_SHA = "dae569606fe57d6b9a4a066e7936c95ece0e76db40cb67cb7445755fa2bb5e0d"
LOCK_SHA = "b9d0233eedafb765a32bfa86ea5eb5dfd103b106c6d1794ddd049774c30f50ad"
PARENT_COMMIT = "5cf0bacd5e2868e190659b10aab12141c3e225dc"
COLLECTOR_SHA = "b7d8800c871a6f17387cf64500487700b268b0f6006dd0a75b8a00833654339f"
EXTERNAL = {
    "cache-control-v002/run_cold_stage.py": WORKSPACE
    / "outputs/benchmark/cache-control-v002/run_cold_stage.py",
    "matrix-plan-003/agentic-tasks-headroom.json": WORKSPACE
    / "outputs/benchmark/matrix-plan-003/agentic-tasks-headroom.json",
    "reset_owned_prefix.py": AUTHOR / "scripts/reset_owned_prefix.py",
    "run_authenticated.py": AUTHOR / "scripts/run_authenticated.py",
    "snapshot_evidence.py": AUTHOR / "scripts/snapshot_evidence.py",
}
REPORT = {"scope": "CPU fixture; no package code, model, CUDA or heldout executed"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(*argv):
    return subprocess.run(
        [sys.executable, "-B", *map(str, argv)],
        capture_output=True, text=True, timeout=30,
    )


def put(root, name, data):
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


class CollectorReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current = COLLECTOR.read_bytes()
        assert sha(cls.current) == COLLECTOR_SHA
        cls.old = subprocess.check_output(
            ["git", "show", PARENT_COMMIT + ":ripple-inference/scripts/hash_run_inputs.py"],
            cwd=ROOT_A,
        )
        cls.release = RELEASE.read_bytes()
        assert sha(cls.release) == RELEASE_SHA
        REPORT.update(collector_sha256=sha(cls.current),
                      parent_commit=PARENT_COMMIT,
                      parent_git_blob_sha256=sha(cls.old),
                      materializer_sha256=sha(MATERIALIZER.read_bytes()),
                      release_sha256=sha(cls.release))

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="collector-review-", dir=HERE)
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def fixture(self, name, released=True, collector=None):
        root = self.base / name
        root.mkdir()
        put(root, "hash_run_inputs.py", collector or self.current)
        put(root, "fixture.json", b'{"fixture_only":true}\n')
        put(root, "serve_guarded.py", b"# CPU fixture only\r\n")
        put(root, "models.lock.json", b'{"fixture_only":true}\n')
        put(root, "run_authenticated.py", EXTERNAL["run_authenticated.py"].read_bytes())
        (root / "runs/fixture").mkdir(parents=True)
        if not released:
            return root, {}
        with tarfile.open(fileobj=io.BytesIO(self.release), mode="r:") as archive:
            members = archive.getmembers()
            self.assertEqual(len(members), 27)
            for member in members:
                self.assertTrue(member.isfile() and not member.linkname)
                self.assertNotIn("..", Path(member.name).parts)
                self.assertFalse(Path(member.name).is_absolute())
                put(root, member.name, archive.extractfile(member).read())
        lock_bytes = (root / "final-validation-v002/source-lock.json").read_bytes()
        self.assertEqual(sha(lock_bytes), LOCK_SHA)
        refs = json.loads(lock_bytes)["files"]
        self.assertEqual(len(refs), 31)
        for relative, source in EXTERNAL.items():
            content = source.read_bytes()
            self.assertEqual(sha(content), refs[relative])
            put(root, relative, content)
        for relative, expected in refs.items():
            self.assertEqual(sha((root / relative).read_bytes()), expected)
        # Scaffolding for the collector's independent legacy directory rule.
        # This is not the production matrix manifest or a changed source lock.
        task = "matrix-plan-003/agentic-tasks-headroom.json"
        legacy = {
            "fixture_only": True,
            "source_hashes_by_deployed_relative_path": {task: refs[task]},
            "package_file_sha256": {"agentic-tasks-headroom.json": refs[task]},
        }
        put(root, "matrix-plan-003/source-manifest.json",
            json.dumps(legacy).encode())
        return root, refs

    def collect(self, root, label=None):
        args = [root / "hash_run_inputs.py", "--root", root,
                "--run-id", "fixture", "--source-commit", "0" * 40]
        if label:
            args += ["--snapshot-label", label]
        return run(*args)

    def test_only_three_additions_and_legacy_snapshot_equivalence(self):
        normalized = self.current.replace(b"\r\n", b"\n")
        lines = [
            b"        ('final-validation-v002/source-lock.json', 'files', None),\n",
            b"                           ('bench-v3-r4-isinstance',['*.py','*.json','README.md','.gitattributes']),\n",
            b"                           ('final-validation-v002',['*.py','*.json','*.md']),\n",
        ]
        for line in lines:
            self.assertEqual(normalized.count(line), 1)
            normalized = normalized.replace(line, b"")
        self.assertEqual(normalized, self.old.replace(b"\r\n", b"\n"))
        maps = []
        for label, source in (("old", self.old), ("new", self.current)):
            root, _ = self.fixture(label, released=False, collector=source)
            result = self.collect(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((root / "runs/fixture/inputs-manifest.json").read_bytes())
            maps.append({r["path"]: r for r in manifest["files"]
                         if r["path"] != "hash_run_inputs.py"})
            self.assertEqual(manifest["runtime_dependency_checks"], [])
        self.assertEqual(*maps)
        REPORT["legacy_fixture_identical_except_collector_source"] = True

    def test_released_closure_hashes_materialize_and_no_overwrite(self):
        root, refs = self.fixture("released")
        result = self.collect(root)
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest_path = root / "runs/fixture/inputs-manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        records = {r["path"]: r for r in manifest["files"]}
        required = dict(refs, **{"final-validation-v002/source-lock.json": LOCK_SHA})
        for name, expected in required.items():
            self.assertEqual(records[name]["sha256"], expected)
        checks = [c for c in manifest["runtime_dependency_checks"]
                  if c["manifest"] == "final-validation-v002/source-lock.json"]
        self.assertEqual(checks, [{"manifest": "final-validation-v002/source-lock.json",
                                 "references_verified": 31, "sha256": LOCK_SHA}])
        archive_path = root / "runs/fixture/inputs-snapshot.tar"
        archive = archive_path.read_bytes()
        self.assertEqual(sha(archive), manifest["source_snapshot"]["sha256"])
        self.assertEqual(len(archive), manifest["source_snapshot"]["bytes"])
        restored = self.base / "restored"
        check = run(MATERIALIZER, "--manifest", manifest_path,
                    "--destination", restored)
        self.assertEqual(check.returncode, 0, check.stderr)
        restored_files = {p.relative_to(restored).as_posix()
                          for p in restored.rglob("*") if p.is_file()}
        self.assertEqual(restored_files, set(records))
        for name, record in records.items():
            data = (restored / name).read_bytes()
            self.assertEqual(data, (root / name).read_bytes())
            self.assertEqual(len(data), record["bytes"])
            self.assertEqual(sha(data), record["sha256"])
        original_manifest = manifest_path.read_bytes()
        refusal = self.collect(root)
        self.assertNotEqual(refusal.returncode, 0)
        self.assertIn("Inputs already frozen", refusal.stderr)
        self.assertEqual(manifest_path.read_bytes(), original_manifest)
        self.assertEqual(archive_path.read_bytes(), archive)
        REPORT["released_fixture"] = {
            "required_references": 31, "lock_itself_included": True,
            "total_snapshot_files": len(records),
            "archive_sha256": sha(archive), "archive_bytes": len(archive),
            "all_paths_sizes_hashes_and_restored_bytes_verified": True,
            "overwrite_refused_preserving_both_outputs": True,
            "materializer_report": json.loads(check.stdout),
        }

    def test_each_external_dependency_tamper_refused_before_snapshot(self):
        rejected = []
        for index, name in enumerate(EXTERNAL):
            with self.subTest(dependency=name):
                root, _ = self.fixture(f"tampered-{index}")
                path = root / name
                path.write_bytes(path.read_bytes() + b"\n# review tamper\n")
                result = self.collect(root)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Runtime dependency hash mismatch", result.stderr)
                self.assertFalse((root / "runs/fixture/inputs-manifest.json").exists())
                self.assertFalse((root / "runs/fixture/inputs-snapshot.tar").exists())
                rejected.append(name)
        REPORT["tampered_dependencies_refused_without_outputs"] = rejected


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(CollectorReview)
    )
    REPORT["pass"] = result.wasSuccessful()
    REPORT["tests_run"] = result.testsRun
    (HERE / "REVIEW.json").write_text(json.dumps(REPORT, indent=2) + "\n")
    raise SystemExit(not result.wasSuccessful())
