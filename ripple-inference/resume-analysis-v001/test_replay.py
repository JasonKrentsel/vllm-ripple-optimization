import argparse
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import replay_long_pair as replay

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HELPER = ROOT / "outputs/benchmark/cache-control-v002/run_cold_stage.py"
VALIDATOR = ROOT / "outputs/benchmark/cache-control-v002/validate_matrix_streams.py"
CACHE = replay.load_helper(HELPER)
sys.path.insert(0, str(ROOT / "outputs/benchmark/matrix-report-v001"))
import test_report as fixtures


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


def metrics(queries=100, hits=0, active=0, process=1):
    return ('vllm:num_requests_running{model_name="ripple"} ' + str(active) + '\n'
            'vllm:num_requests_waiting{model_name="ripple"} 0\n'
            'vllm:prefix_cache_queries_total{model_name="ripple"} ' + str(queries) + '\n'
            'vllm:prefix_cache_hits_total{model_name="ripple"} ' + str(hits) + '\n'
            'process_start_time_seconds ' + str(process) + '\n')


class FakeHTTP:
    def __init__(self, busy=False, reset=True, drift=False, hit_count=100, disappeared=False):
        self.calls, self.scrapes = [], 0
        self.busy, self.reset, self.drift, self.hit_count, self.disappeared = busy, reset, drift, hit_count, disappeared

    def request(self, path, method="GET", credential="normal"):
        self.calls.append((path, method))
        if path == "/v1/models":
            return {"status": 401 if credential == "none" else 200, "body": '{}'}
        if path == "/metrics":
            self.scrapes += 1
            count = self.scrapes
            body = metrics(100 if count <= 4 else 120 if count <= 8 else 140,
                           self.hit_count if count >= 9 else 0, int(self.busy),
                           2 if self.drift and count >= 7 else 1)
            if self.disappeared and count >= 9:
                body = '\n'.join(line for line in body.splitlines() if 'prefix_cache_hits_total' not in line)
            return {"status": 200, "body": body}
        return {"status": 200, "body": json.dumps({"success": self.reset})}


class Tests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.plan, self.prep, self.tok = [self.root / name for name in ("plan", "prep", "tokenizer")]
        self.plan.mkdir(); self.tok.mkdir()
        (self.plan / "source-manifest.json").write_text('{}')
        (self.plan / "audit_prepared.py").write_text('# fake auditor')
        (self.root / "inputs.json").write_text('{}')
        source = self.root / "template"
        fixtures.fixture(source, "reasoning", 2)
        self.expected = replay.read(source / "prepared-cases.json")
        self.expected[0]["context"] = "32k"
        for role in replay.ROLES:
            write(self.prep / role / "prepared-cases.json", self.expected)
        for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja"):
            (self.tok / name).write_text(name)
        write(self.prep / "prepared-audit.json", {"pass": True, "audit_sha256": CACHE.sha(self.plan / "audit_prepared.py"),
              "prepared_sha256": {str(self.prep / role / "prepared-cases.json"): CACHE.sha(self.prep / role / "prepared-cases.json") for role in replay.ROLES},
              "tokenizer_sha256": {path.name: CACHE.sha(path) for path in self.tok.iterdir()}})
        strict = self.root / "bench-v3-r2"
        strict.mkdir()
        for name in replay.STRICT_SHA:
            shutil.copyfile(ROOT / "outputs/benchmark-design/bench-v3-r2" / name, strict / name)
        self.args = argparse.Namespace(root=str(self.root), plan=str(self.plan), prepared_dir=str(self.prep), tokenizer=str(self.tok),
                   server_manifest=str(self.root / "inputs.json"), helper_file=str(HELPER), validator_file=str(VALIDATOR),
                   stage="reasoning-32k-c2", output=str(self.root / "pair"), python=sys.executable, bash="bash",
                   base_url="http://127.0.0.1:8000", api_key_env="REPLAY_TEST_KEY", model="ripple", settle_seconds=.1)
        self.workload_labels = []

    def run_pair(self, http=None, mutate_warm=False, fail_cold_strict=False):
        http = http or FakeHTTP()
        def runner(command, **kwargs):
            if command[0] != "bash":
                if fail_cold_strict and "strict-cold.json" in command[-1]:
                    return subprocess.CompletedProcess(command, 1)
                return subprocess.run(command, **kwargs)
            env = kwargs["env"]
            label = env["CACHE_LABEL"]
            self.workload_labels.append(label)
            stage = Path(env["RUN_DIR"]) / ("matrix003-" + self.args.stage)
            group_id = fixtures.fixture(stage, "reasoning", 2)
            write(stage / "prepared-cases.json", self.expected)
            manifest = replay.read(stage / "manifest.json")
            manifest["args"]["cache_label"] = label
            write(stage / "manifest.json", manifest)
            if mutate_warm and label == replay.WARM_LABEL:
                path = stage / group_id / "request_1/request.json"
                payload = replay.read(path); payload["model"] = "different"
                write(path, payload)
            return subprocess.CompletedProcess(command, 0)
        with patch.dict(os.environ, {"REPLAY_TEST_KEY": "fake-replay-secret"}), patch.object(CACHE, "verify_package"), patch.object(replay, "input_hashes", return_value={"fixed": "a" * 64}):
            result = replay.execute(self.args, CACHE, http=http, runner=runner, sleep=lambda duration: None)
        return result, http

    def test_exact_replay_once_reset_both_strict_real_validator(self):
        result, http = self.run_pair()
        self.assertTrue(result["pass"], result)
        self.assertEqual(self.workload_labels, [replay.COLD_LABEL, replay.WARM_LABEL])
        self.assertEqual(sum(method == "POST" for path, method in http.calls), 1)
        self.assertTrue(result["exact_payload_identity_pass"])
        self.assertTrue(result["positive_device_cache_hit_delta_observed"])
        self.assertIsNone(result["both_lanes_reported_positive_cached_tokens"])
        self.assertTrue((Path(self.args.output) / "warm-cache-evidence/after-replay-settled.prom").is_file())

    def test_busy_and_false_reset_never_run_workload(self):
        for options in ({"busy": True}, {"reset": False}):
            self.args.output = str(self.root / ('pair-' + next(iter(options))))
            result, http = self.run_pair(FakeHTTP(**options))
            self.assertFalse(result["pass"])
            self.assertFalse(result["warm_started"])
        self.assertEqual(self.workload_labels, [])

    def test_cold_strict_failure_prevents_replay(self):
        result, _ = self.run_pair(fail_cold_strict=True)
        self.assertFalse(result["pass"])
        self.assertFalse(result["warm_started"])
        self.assertEqual(self.workload_labels, [replay.COLD_LABEL])

    def test_process_drift_prevents_replay(self):
        result, _ = self.run_pair(FakeHTTP(drift=True))
        self.assertFalse(result["pass"])
        self.assertFalse(result["warm_started"])

    def test_actual_payload_change_fails_pair(self):
        result, _ = self.run_pair(mutate_warm=True)
        self.assertFalse(result["pass"])
        self.assertFalse(result["exact_payload_identity_pass"])

    def test_missing_counter_preserves_failure(self):
        result, _ = self.run_pair(FakeHTTP(disappeared=True))
        self.assertFalse(result["pass"])
        self.assertTrue(result["warm_started"])

    def test_zero_hits_not_called_warm_hit(self):
        result, _ = self.run_pair(FakeHTTP(hit_count=0))
        self.assertTrue(result["pass"], result)
        self.assertFalse(result["positive_device_cache_hit_delta_observed"])
        self.assertEqual(result["warm_cache_effect_status"], "replay_completed_but_no_positive_hit_evidence")

    def test_intermediate_counter_reset_cannot_be_masked_by_recovery(self):
        class ResetThenRecover(FakeHTTP):
            def __init__(self, reset_scrape):
                super().__init__()
                self.reset_scrape = reset_scrape

            def request(self, path, method="GET", credential="normal"):
                response = super().request(path, method, credential)
                if path == "/metrics" and self.scrapes == self.reset_scrape:
                    response["body"] = metrics(90 if self.reset_scrape == 5 else 110, 0)
                return response
        for scrape in (5, 9):
            self.args.output = str(self.root / ("reset-pair-" + str(scrape)))
            result, _ = self.run_pair(ResetThenRecover(scrape))
            self.assertFalse(result["pass"])
            self.assertIn("counter coverage/reset", result["error"])
            if scrape == 5:
                self.assertFalse(result["warm_started"])

    def test_existing_output_refused(self):
        Path(self.args.output).mkdir()
        with self.assertRaises(ValueError):
            self.run_pair()


if __name__ == "__main__":
    unittest.main()
