"""Focused local metadata hash-chain tests for served model aliases."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from compare_speed import TARGET_REPO, TARGET_REVISION, compare
from test_compare_speed import change, fixture, write


HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class AliasIdentityTests(unittest.TestCase):
    def setUp(self):
        temp_root = HERE / "test-temp"
        temp_root.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=temp_root)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.a, self.b = self.root / "a", self.root / "b"
        self.group = fixture(self.a)
        fixture(self.b)
        change(self.b / self.group / "request_0/request.json", lambda value: value.update(model="different-served-name"))
        self.models = self.root / "models.lock.json"
        write(self.models, [{"repo": TARGET_REPO, "revision": TARGET_REVISION,
                             "files": [{"path": "tokenizer.json", "sha256": "a" * 64},
                                       {"path": "tokenizer_config.json", "sha256": "b" * 64},
                                       {"path": "model.safetensors", "sha256": "c" * 64}]}])
        self.inputs_a, self.inputs_b = self.root / "server-a.json", self.root / "server-b.json"
        self.rebuild_chain()

    def rebuild_chain(self):
        for label, run, path in (("a", self.a, self.inputs_a), ("b", self.b, self.inputs_b)):
            write(path, {"run_id": label, "files": [{"path": "models.lock.json", "sha256": sha(self.models)}]})
            def update(value):
                value["args"]["server_manifest"] = "/recorded/server-" + label + ".json"
                value["input_sha256"][value["args"]["server_manifest"]] = sha(path)
            change(run / "manifest.json", update)

    def run_comparison(self):
        return compare(self.a, self.b, server_inputs_a=self.inputs_a, server_inputs_b=self.inputs_b, model_manifest=self.models)

    def test_different_alias_requires_proof_and_valid_chain_allows_only_model(self):
        result = compare(self.a, self.b)
        self.assertEqual(result["pairs"][0]["comparison_status"], "comparison_unavailable")
        result = self.run_comparison()
        self.assertTrue(result["all_pairs_qualified"])
        self.assertTrue(result["model_alias_identity_proof"]["passed"])
        pair = result["pairs"][0]["requests"][0]
        self.assertTrue(pair["served_model_aliases"]["difference_allowed_by_verified_model_hash_chain"])
        change(self.b / self.group / "request_0/request.json", lambda value: value.update(temperature=.1))
        self.assertFalse(self.run_comparison()["all_pairs_qualified"])

    def test_tampered_server_input_cannot_be_used(self):
        with self.inputs_a.open("a") as handle:
            handle.write("\n")
        result = self.run_comparison()
        self.assertFalse(result["model_alias_identity_proof"]["passed"])
        self.assertEqual(result["pairs"][0]["comparison_status"], "comparison_unavailable")

    def test_common_model_manifest_must_match_both_locks(self):
        with self.models.open("a") as handle:
            handle.write("\n")
        result = self.run_comparison()
        self.assertFalse(result["model_alias_identity_proof"]["passed"])
        self.assertIsNone(result["pairs"][0]["requests"][0]["observed_full_phase_ratio_b_over_a"])

    def test_hash_chain_alone_does_not_allow_wrong_target_revision(self):
        change(self.models, lambda value: value[0].update(revision="incorrect"))
        self.rebuild_chain()
        self.assertFalse(self.run_comparison()["model_alias_identity_proof"]["passed"])

    def test_hash_chain_alone_does_not_allow_wrong_target_repo_or_tokenizer(self):
        original = json.loads(self.models.read_text())
        change(self.models, lambda value: value[0].update(repo="Different/Model"))
        self.rebuild_chain()
        self.assertFalse(self.run_comparison()["model_alias_identity_proof"]["passed"])
        write(self.models, original)
        change(self.models, lambda value: value[0]["files"][0].update(sha256="e" * 64))
        self.rebuild_chain()
        self.assertFalse(self.run_comparison()["model_alias_identity_proof"]["passed"])

    def test_missing_ambiguous_or_incomplete_manifest_proof_fails(self):
        result = compare(self.a, self.b, server_inputs_a=self.inputs_a)
        self.assertFalse(result["model_alias_identity_proof"]["passed"])
        change(self.inputs_b, lambda value: value["files"].append({"path": "backup/models.lock.json", "sha256": "e" * 64}))
        change(self.b / "manifest.json", lambda value: value["input_sha256"].update({value["args"]["server_manifest"]: sha(self.inputs_b)}))
        self.assertFalse(self.run_comparison()["model_alias_identity_proof"]["passed"])


if __name__ == "__main__":
    unittest.main()
