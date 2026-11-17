"""Regression checks against a private local copy of the archived B002 case."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from qualify_coding import qualify
from revalidate import HERE, load, dump

REPO = HERE.parents[2]
ARCHIVE = REPO.parent / "pod-b-speculation/ripple-inference/results/pod-b-fp8-width15-candidate-002"
CACHE = REPO.parents[1] / "benchmark/cache-control-v002/run_cold_stage.py"
STAGE = "matrix003-coding-short-c2"


@unittest.skipUnless(ARCHIVE.is_dir() and CACHE.is_file(), "Requires recorded B002 archive and original cache helper")
class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=HERE)
        base = Path(self.temp.name)
        self.run = base / ARCHIVE.name
        self.run.mkdir()
        for name in (STAGE, "cache-control-" + STAGE):
            shutil.copytree(ARCHIVE / name, self.run / name)
        shutil.copy2(ARCHIVE / "inputs-manifest.json", self.run / "inputs-manifest.json")
        self.validation = base / "revalidation.json"
        shutil.copy2(HERE / "revalidation-002/revalidation.json", self.validation)

    def tearDown(self):
        self.temp.cleanup()

    def result(self):
        return qualify(self.run / STAGE, self.validation, CACHE)

    def test_actual_coverage_correction_qualifies_separately(self):
        result = self.result()
        self.assertTrue(result["evaluator_vnext_qualified"])
        self.assertFalse(result["original_stage_eligible"])
        self.assertFalse(result["cache_original_binding"]["pass"])
        self.assertTrue(result["cache_mechanics_independently_pass"])
        self.assertEqual(result["original_cache_stage_returncode"], 1)

    def test_failed_new_semantics_cannot_qualify(self):
        data = load(self.validation)
        for item in data["items"]:
            if item["key"].startswith(ARCHIVE.name + "/" + STAGE):
                item["new_semantic_gate"] = False
        dump(self.validation, data)
        self.assertFalse(self.result()["evaluator_vnext_qualified"])

    def test_changed_final_code_rejected(self):
        code = next((self.run / STAGE).rglob("generated_module.py"))
        code.write_text(code.read_text() + "\n# changed\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "artifact bytes changed"):
            self.result()

    def test_cache_counter_loss_cannot_use_exit_exception(self):
        path = self.run / ("cache-control-" + STAGE) / "after-stage-settled.prom"
        text = "\n".join(line for line in path.read_text().splitlines() if "prefix_cache" not in line)
        path.write_text(text + "\n", encoding="utf-8")
        self.assertFalse(self.result()["evaluator_vnext_qualified"])

    def test_missing_primary_nvml_sample_cannot_qualify(self):
        path = self.run / STAGE / "telemetry.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        rows[0]["gpu_memory_source"] = "nvidia_smi_used_fallback"
        path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
        self.assertFalse(self.result()["evaluator_vnext_qualified"])

    def test_changed_actual_payload_rejected(self):
        path = next((self.run / STAGE).rglob("request.json"))
        data = load(path)
        data["temperature"] = 0.75
        dump(path, data)
        self.assertFalse(self.result()["evaluator_vnext_qualified"])

    def test_final_usage_counter_disagreement_cannot_qualify(self):
        path = next((self.run / STAGE).rglob("stream.jsonl"))
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        for row in reversed(rows):
            usage = row["event"].get("usage")
            if usage and type(usage.get("completion_tokens")) is int:
                usage["completion_tokens"] += 1
                break
        path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
        self.assertFalse(self.result()["evaluator_vnext_qualified"])


if __name__ == "__main__":
    unittest.main()
