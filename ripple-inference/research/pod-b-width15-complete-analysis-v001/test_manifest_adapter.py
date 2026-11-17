import json
from pathlib import Path
import unittest

from qualify_coding_inputs import qualify

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RUN = REPO.parent / "pod-b-speculation/ripple-inference/results/pod-b-fp8-width7-repeat-003"
HELPER = REPO.parents[1] / "benchmark/cache-control-v002/run_cold_stage.py"


@unittest.skipUnless(RUN.is_dir() and HELPER.is_file(), "Requires complete recorded B003 archive")
class ManifestBindingTests(unittest.TestCase):
    def test_corrected_recorded_manifest_qualifies(self):
        result = qualify(RUN / "matrix003-coding-short-c2", HERE / "revalidation-all-003/revalidation.json",
                         HELPER, RUN / "inputs-manifest.git-correction001.json")
        self.assertTrue(result["evaluator_vnext_qualified"])
        self.assertFalse(result["original_stage_eligible"])
        self.assertEqual(result["server_inputs_sha256"], "4bc329dcb82fd7fc07a63e6306ac3bba51312d3abf1fb7785e76c743ff4c9659")

    def test_original_invalid_manifest_still_rejected(self):
        result = qualify(RUN / "matrix003-coding-short-c2", HERE / "revalidation-all-003/revalidation.json",
                         HELPER, RUN / "inputs-manifest.json")
        self.assertFalse(result["evaluator_vnext_qualified"])
        self.assertIn("Server input hash differs from recorded run", result["errors"])

    def test_adapter_default_does_not_silently_choose_correction(self):
        result = qualify(RUN / "matrix003-coding-short-c2", HERE / "revalidation-all-003/revalidation.json", HELPER)
        self.assertFalse(result["evaluator_vnext_qualified"])
        self.assertEqual(Path(result["server_inputs_path"]).name, "inputs-manifest.json")


if __name__ == "__main__":
    unittest.main()
