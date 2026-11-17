"""Supplemental semantic recovery must never waive unrelated archived failures."""
import copy
import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
WORKTREES = next(p for p in HERE.parents if p.name == "worktrees")
ROOT = WORKTREES / "benchmark-validation/ripple-inference"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reader = load(ROOT / "research/evaluator-isinstance-v001/revalidate.py", "review_isinstance_gate")
binder = load(ROOT / "matrix-report-v001/report_matrix.py", "review_existing_phase_binder")


def fixture(recovered=False, qualified=True):
    group = "meaningful-coding-4k-c1"
    rate = {"available": True, "start_s": 1.0, "end_s": 2.0, "duration_s": 1.0,
            "tokens_per_second": 512.0, "observed_tokens": 512, "fixed_window_complete": True}
    request = {"artifact_issues": [], "finish_reason": "stop", "forced_length": False,
               "context_count_pass": True, "controller_time_scope_pass": True,
               "strict_final_reconciled": True, "strict_counter_errors": [],
               "primary_full": rate, "primary_first512": {"available": True}, "_wall_started_unix": 100.0}
    stage = {"group": group, "qualified": qualified, "errors": [], "memory": {"pass": True},
             "telemetry": {"no_observed_preemptions_or_retractions": True},
             "cache": {"pass": True, "benchmark_returncode": 1 if recovered else 0, "strict_returncode": 1 if recovered else 0},
             "strict": {"errors": ["Strict group is not literally eligible"] if recovered else [],
                        "groups": [{"id": group, "strict_speed_ranking_eligible": not recovered,
                                    "original_speed_ranking_eligible": not recovered,
                                    "requests": [{"strict_accounting_eligible": not recovered,
                                     "errors": [], "final_usage_reconciled": True,
                                     "phase": "post_first_burst", "measured_phase": rate}]}]},
             "requests": [request], "aggregate": {"available": True, "aggregate_active_interval_tps": 512.0}}
    old = {"pass": not recovered}
    if recovered:
        old["tests"] = {"error": "ValueError: Calls must target safe builtins or declared exercise functions"}
    record = {"status": "evaluated_natural", "old_pass_reproduced": True, "old_quality_pass": not recovered,
              "old_oracle": old, "new_oracle": {"pass": True, "integer_output_contract_pass": True, "tests": {"cases": [{}] * 96}},
              "transport_complete": True, "source_identity_pass": True}
    return stage, [record]


class SupplementalBoundaryTests(unittest.TestCase):
    def test_unchanged_pass_requires_original_qualification(self):
        stage, records = fixture(qualified=True)
        self.assertTrue(reader.supplement_gate(stage, records, binder)["pass"])
        stage["qualified"] = False
        stage["cache"].update(benchmark_returncode=1, strict_returncode=1)
        self.assertFalse(reader.supplement_gate(stage, records, binder)["pass"])

    def test_documented_recovery_retains_all_other_gates(self):
        stage, records = fixture(recovered=True, qualified=False)
        self.assertTrue(reader.supplement_gate(stage, records, binder)["pass"])
        for kind in ("stream", "memory", "strict_source", "transport", "cap", "coverage"):
            altered, replay = copy.deepcopy(stage), copy.deepcopy(records)
            if kind == "stream": altered["requests"][0]["strict_counter_errors"] = ["decreasing cumulative count"]
            if kind == "memory": altered["memory"]["pass"] = False
            if kind == "strict_source": altered["strict"]["errors"].append("Strict report source hash differs")
            if kind == "transport": replay[0]["transport_complete"] = False
            if kind == "cap": replay[0]["status"] = "capped_inconclusive"
            if kind == "coverage": replay.append(copy.deepcopy(replay[0]))
            with self.subTest(kind=kind):
                self.assertFalse(reader.supplement_gate(altered, replay, binder)["pass"])

    def test_unrelated_old_failure_cannot_be_excused(self):
        stage, records = fixture(recovered=True, qualified=False)
        records[0]["old_oracle"]["tests"]["error"] = "TypeError: Wrong implementation"
        self.assertFalse(reader.supplement_gate(stage, records, binder)["pass"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
