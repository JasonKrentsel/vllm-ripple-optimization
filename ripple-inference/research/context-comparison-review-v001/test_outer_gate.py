"""A failed outer evidence gate must erase all qualified ratios, even if the frozen comparator passes."""
import argparse
import copy
import importlib.util
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
WORKTREES = next(p for p in HERE.parents if p.name == "worktrees")
SOURCE = WORKTREES / "benchmark-validation/ripple-inference/research/context-comparison-v001/compare_context.py"
spec = importlib.util.spec_from_file_location("reviewed_context_comparator", SOURCE)
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)


class OuterGateTest(unittest.TestCase):
    def test_outer_failure_clears_pair_and_request_qualified_ratios(self):
        with tempfile.TemporaryDirectory(prefix=".review-", dir=HERE) as tmp:
            roots = [Path(tmp) / name for name in reader.PAIRS["a026-a027"]]
            group = reader.GROUPS[0]
            directories = [root / ("context-v001-" + group) for root in roots]
            for directory in directories:
                directory.mkdir(parents=True)
                (directory / "summary.json").write_text("{}")
            side = {"hashes": {k: "same" for k in ("actual_request_bytes", "reasoning_content_utf8", "content_utf8")}}
            stages = [{"directory": str(d), "qualified": i == 1, "requests": [copy.deepcopy(side)], "status": "synthetic"} for i, d in enumerate(directories)]
            pair = {"id": group, "comparison_status": "qualified", "qualified_aggregate_phase_ratio_b_over_a": 2.0,
                    "requests": [{"a": {"payload": {}}, "b": {"payload": {}}, "comparison_status": "qualified",
                                  "qualified_full_phase_ratio_b_over_a": 2.0, "qualified_first512_ratio_b_over_a": 2.0}]}
            comparison = {"pairs": [pair], "global_comparison_issues": [], "model_alias_identity_proof": {}}
            args = argparse.Namespace(a=str(roots[0]), b=str(roots[1]), pair="a026-a027", cache_helper="unused",
                                      prepared_a="unused-a", prepared_b="unused-b", source_lock="unused", model_manifest="unused")
            with patch.object(reader, "GROUPS", [group]), patch.object(reader, "readers", return_value={"comparator": SimpleNamespace(compare=lambda *a, **k: comparison)}), \
                    patch.object(reader, "bind_run", return_value={"gpu_uuid": "same", "models_lock_sha256": "same"}), patch.object(reader, "stage", side_effect=stages):
                result = reader.compare(args)
            row = result["groups"][0]
            self.assertFalse(row["qualified"])
            self.assertIsNone(row["qualified_aggregate_ratio_b_over_a"])
            self.assertEqual(row["comparison"]["frozen_comparator_status_before_outer_gates"], "qualified")
            self.assertEqual(row["comparison"]["comparison_status"], "matched_not_qualified")
            self.assertIsNone(row["comparison"]["qualified_aggregate_phase_ratio_b_over_a"])
            self.assertIsNone(row["comparison"]["requests"][0]["qualified_full_phase_ratio_b_over_a"])
            self.assertIsNone(row["comparison"]["requests"][0]["qualified_first512_ratio_b_over_a"])
            self.assertEqual(result["qualified_group_count"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
