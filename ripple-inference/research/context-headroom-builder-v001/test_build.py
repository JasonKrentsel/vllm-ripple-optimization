"""Exercise the CLI: byte-bound inputs, exact cap delta, and refusal before writes."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


def raw(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix=".test-headroom-", dir=HERE)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.prepared = self.root / "original"
        self.prepared.mkdir()
        self.output = self.root / "new"
        self.groups = []
        for context, concurrency, prompt in (("4k", 1, 4095), ("114k", 2, 114688)):
            gid = f"meaningful-coding-{context}-c{concurrency}"
            requests = [{"task": {"id": "repository_coding-42", "category": "coding", "checker": "external", "max_tokens": 4096},
                         "messages": [{"role": "user", "content": "Preserve exact text: \\n unicode \u03bb and max_tokens:4096"}],
                         "max_tokens": 4096, "local_prompt_tokens": prompt, "seed": 42 + i}
                        for i in range(concurrency)]
            self.groups.append({"id": gid, "category": "coding", "context": context, "concurrency": concurrency,
                                "repeat": 0, "target_prompt_tokens": 4096 if context == "4k" else 114688, "requests": requests})
        self.source = {"prepare.py": "a" * 64, "context_oracle.py": "b" * 64}
        self.lock = self.root / "source-lock.json"
        self.lock.write_bytes(raw({"schema_version": "context-source-lock-v001", "files": {"context-matrix-v001/" + k: v for k, v in self.source.items()}}))
        self.selection = self.root / "selection.json"
        self.selection.write_bytes(raw([g["id"] for g in reversed(self.groups)]))
        self.write_original()

    def write_original(self):
        for g in self.groups:
            (self.prepared / (g["id"] + ".json")).write_bytes(raw([g]))
        (self.prepared / "all-prepared.json").write_bytes(raw(self.groups))
        self.audit = {"cap": 4096, "groups": len(self.groups), "requests": sum(len(g["requests"]) for g in self.groups),
                      "prepared_sha256": {p.name: sha(p.read_bytes()) for p in self.prepared.glob("*.json") if p.name != "prepared-audit.json"},
                      "source_sha256": self.source, "tokenizer_sha256": {n: "c" * 64 for n in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja")},
                      "counts": [{"id": g["id"], "prompt_tokens": [r["local_prompt_tokens"] for r in g["requests"]]} for g in self.groups]}
        (self.prepared / "prepared-audit.json").write_bytes(raw(self.audit))

    def run_cli(self, overrides=None):
        args = {"--prepared": self.prepared, "--output": self.output,
                "--parent-audit-sha256": sha((self.prepared / "prepared-audit.json").read_bytes()),
                "--source-lock": self.lock, "--source-lock-sha256": sha(self.lock.read_bytes()),
                "--selection": self.selection, "--selection-sha256": sha(self.selection.read_bytes())}
        args.update(overrides or {})
        return subprocess.run([sys.executable, "-B", str(HERE / "build.py"), *[str(x) for pair in args.items() for x in pair]], capture_output=True, text=True, timeout=30)

    def test_cli_preserves_all_fields_and_order_changes_only_outer_cap(self):
        originals = {p.name: p.read_bytes() for p in self.prepared.iterdir()}
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        audit = json.loads((self.output / "prepared-audit.json").read_bytes())
        self.assertEqual((self.output / "selection.json").read_bytes(), self.selection.read_bytes())
        self.assertEqual(audit["selected_groups"], [g["id"] for g in reversed(self.groups)])
        self.assertEqual((audit["groups"], audit["requests"], audit["cap"]), (2, 3, 16384))
        self.assertEqual(audit["source_sha256"], self.audit["source_sha256"])
        self.assertEqual(audit["tokenizer_sha256"], self.audit["tokenizer_sha256"])
        self.assertEqual(audit["parent_audit"]["sha256"], sha(originals["prepared-audit.json"]))
        for g in self.groups:
            expected = copy.deepcopy(g)
            for r in expected["requests"]:
                r["max_tokens"] = 16384
            self.assertEqual(json.loads((self.output / (g["id"] + ".json")).read_bytes()), [expected])
        for name, digest in audit["prepared_sha256"].items():
            self.assertEqual(sha((self.output / name).read_bytes()), digest)
        self.assertEqual(originals, {p.name: p.read_bytes() for p in self.prepared.iterdir()})
        self.assertEqual(sum(len(c["changes"]) for c in audit["exact_structural_diff"]), 3)
        before = {p.name: p.read_bytes() for p in self.output.iterdir()}
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.output.iterdir()})

    def test_context_overflow_fails_before_output(self):
        self.groups[1]["requests"][0]["local_prompt_tokens"] = 114689
        self.write_original()
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertFalse(self.output.exists())

    def test_each_explicit_input_pin_is_enforced(self):
        for flag in ("--parent-audit-sha256", "--source-lock-sha256", "--selection-sha256"):
            with self.subTest(flag=flag):
                self.assertNotEqual(self.run_cli({flag: "0" * 64}).returncode, 0)
                self.assertFalse(self.output.exists())

    def test_changed_unselected_original_file_is_rejected(self):
        self.selection.write_bytes(raw([self.groups[0]["id"]]))
        p = self.prepared / (self.groups[1]["id"] + ".json")
        p.write_bytes(p.read_bytes() + b" ")
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertFalse(self.output.exists())

    def test_bad_selection_is_rejected_before_output(self):
        for selected in ([], [self.groups[0]["id"]] * 2, ["../escape"], ["meaningful-general-32k-c1"]):
            with self.subTest(selected=selected):
                self.selection.write_bytes(raw(selected))
                self.assertNotEqual(self.run_cli().returncode, 0)
                self.assertFalse(self.output.exists())

    def test_rehashed_source_mismatch_is_rejected(self):
        self.source["context_oracle.py"] = "d" * 64
        self.write_original()
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertFalse(self.output.exists())

    def test_output_cannot_be_inside_original_root(self):
        nested = self.prepared / "changed"
        self.assertNotEqual(self.run_cli({"--output": nested}).returncode, 0)
        self.assertFalse(nested.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
