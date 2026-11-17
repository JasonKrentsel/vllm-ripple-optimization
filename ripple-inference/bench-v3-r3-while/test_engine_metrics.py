"""Mock-wire tests for both engines; no endpoint/GPU is contacted."""
import copy
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from capacity_evidence import audit
from engine_metrics import normalize_speculation, speculation_is_active
from ripple_bench import Client
from telemetry import Telemetry, normalized_server_metrics, prometheus_values


SG_DETAIL = {"spec_accept_rate": 0.25, "spec_accept_length": 2.0, "spec_cap_length": 0.0,
             "spec_block_accept_length": 0.0, "spec_num_correct_drafts": 4,
             "spec_num_proposed_drafts": 16, "spec_verify_ct": 4,
             "spec_correct_drafts_histogram": [1, 2, 1], "spec_cap_lens_histogram": []}
VLLM_DETAIL = {"num_spec_steps": 3, "num_draft_tokens": 12, "num_verified_draft_tokens": 10,
               "num_accepted_draft_tokens": 6}


def events_response(events):
    body = "".join("data: " + json.dumps(event) + "\n\n" for event in events) + "data: [DONE]\n\n"
    return io.BytesIO(body.encode())


class EngineTests(unittest.TestCase):
    def tempdir(self):
        root = Path(__file__).resolve().parent / "test-temp"
        root.mkdir(exist_ok=True)
        result = tempfile.TemporaryDirectory(dir=root)
        self.assertEqual(Path(result.name).resolve().parent, root)
        return result

    def test_both_wire_payloads_usage_and_raw_preservation(self):
        for engine in ("vllm", "sglang"):
            seen = []
            def urlopen(request, timeout):
                seen.append(json.loads(request.data))
                events = [{"choices": [{"index": 0, "delta": {"reasoning": "Thinking."}}]},
                          {"choices": [{"index": 0, "delta": {"content": "READY"}, "finish_reason": "stop"}]}]
                if engine == "sglang":
                    events.append({"choices": [], "sglext": {"spec_tokens_details": SG_DETAIL, "other_extension": [1, 2]}})
                final = {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20}}
                if engine == "vllm":
                    final["metrics"] = {"speculative_decoding": VLLM_DETAIL}
                events.append(final)
                return events_response(events)
            with self.subTest(engine=engine), patch("urllib.request.urlopen", side_effect=urlopen), self.tempdir() as temp:
                result = Client("http://unused/v1", "model", engine=engine).chat([], temp)
                self.assertIsNone(result["metrics"]["error"])
                self.assertTrue(result["metrics"]["saw_done"])
                self.assertTrue(result["metrics"]["speculation_active"])
                self.assertEqual(result["metrics"]["completion_tokens"], 8)
                self.assertEqual(result["metrics"]["output_chunk_count"], 2)
                self.assertEqual(result["message"]["reasoning_content"], "Thinking.")
                normalized = result["metrics"]["speculative_decoding"]
                if engine == "sglang":
                    self.assertIs(seen[0]["return_spec_tokens_details"], True)
                    self.assertIsNone(normalized["num_draft_tokens"])
                    self.assertIsNone(normalized["num_verified_draft_tokens"])
                    self.assertEqual(normalized["num_draft_tokens_nominal"], 16)
                    self.assertEqual(normalized["num_accepted_draft_tokens"], 4)
                    self.assertEqual(result["metrics"]["sglext_raw"][0]["value"]["other_extension"], [1, 2])
                else:
                    self.assertNotIn("return_spec_tokens_details", seen[0])
                    self.assertEqual(normalized, VLLM_DETAIL)

    def test_missing_extension_is_unavailable_not_zero(self):
        result, provenance = normalize_speculation("sglang", None, [])
        self.assertIsNone(result)
        self.assertEqual(provenance["status"], "unavailable")
        self.assertIsNone(speculation_is_active(result))

    def test_array_shape_preserved_without_guessing_choice_mapping(self):
        raw = [{"location": "event", "value": {"spec_tokens_details": [SG_DETAIL, None, SG_DETAIL]}}]
        before = copy.deepcopy(raw)
        result, provenance = normalize_speculation("sglang", None, raw)
        self.assertIsNone(result)
        self.assertEqual(provenance["status"], "unsupported_shape")
        self.assertEqual(raw, before)

    def test_repeated_details_are_not_summed(self):
        raw = [{"location": "event", "value": {"spec_tokens_details": SG_DETAIL}}] * 2
        result, provenance = normalize_speculation("sglang", None, raw)
        self.assertEqual(result["num_spec_steps"], 4)
        self.assertEqual(provenance["snapshot_count"], 2)

    def test_acceptance_before_terminal_trim_is_not_emitted_token_count(self):
        detail = dict(SG_DETAIL, spec_num_correct_drafts=12, spec_correct_drafts_histogram=[0, 0, 0, 4], spec_accept_rate=0.75)
        result, _ = normalize_speculation("sglang", None, [{"location": "event", "value": {"spec_tokens_details": detail}}])
        self.assertEqual(result["mean_acceptance_length"], 4)
        self.assertEqual(result["server_reported_mean_acceptance_length"], 2)
        self.assertIsNone(result["draft_acceptance_rate"])
        self.assertEqual(result["nominal_draft_acceptance_rate"], 0.75)

    def test_invalid_counter_or_histogram_is_not_normalized(self):
        for edit in [{"spec_verify_ct": -1}, {"spec_num_correct_drafts": True}, {"spec_correct_drafts_histogram": [4]}]:
            detail = dict(SG_DETAIL, **edit)
            result, provenance = normalize_speculation("sglang", None, [{"value": {"spec_tokens_details": detail}}])
            self.assertIsNone(result)
            self.assertEqual(provenance["status"], "invalid")

    def test_sglang_metrics_use_counter_not_old_gauge_or_config_gauges(self):
        values = prometheus_values('sglang:num_running_reqs{tp_rank="0",priority=""} 2\n'
                                   'sglang:num_running_reqs{tp_rank="0",priority="high"} 9\n'
                                   'sglang:num_running_reqs{tp_rank="1",priority=""} 12\n'
                                   'sglang:num_queue_reqs{tp_rank="0"} 0\n'
                                   'sglang:num_retracted_requests_total{tp_rank="0"} 3\n'
                                   'sglang:num_retracted_reqs{tp_rank="0"} 99\n'
                                   'sglang:spec_num_steps{tp_rank="0"} 4\n')
        normalized = normalized_server_metrics(values, "sglang")
        self.assertEqual(normalized["running_requests"], 2)
        self.assertEqual(normalized["waiting_requests"], 0)
        self.assertEqual(list(normalized["interruption_counters"].values()), [3])
        self.assertIn('sglang:spec_num_steps{tp_rank="0"}', values)

    def test_capacity_evidence_both_engines_and_retraction_reject(self):
        for engine, running, counter in [("vllm", "vllm:num_requests_running", "vllm:num_preemptions_total"),
                                         ("sglang", "sglang:num_running_reqs", "sglang:num_retracted_requests_total")]:
            summary = {"pass": True, "engine": engine, "concurrency": 2, "telemetry": {"counter_deltas": {counter: 0}},
                       "request_metrics": [{"wall_started_unix": 100, "first_output_delta_s": 10, "last_output_delta_s": 30},
                                           {"wall_started_unix": 100, "first_output_delta_s": 20, "last_output_delta_s": 40}]}
            samples = [{"wall_unix": 125, "server": {running: 2}}]
            self.assertTrue(audit(summary, samples)["strict_sampled_overlap_gate_pass"])
            summary["telemetry"]["counter_deltas"][counter] = 1
            self.assertFalse(audit(summary, samples)["strict_sampled_overlap_gate_pass"])

    def test_counter_reset_mid_run_is_detected(self):
        client = SimpleNamespace(engine="sglang")
        telemetry = Telemetry(client, "unused")
        telemetry.samples = [{"server": {"sglang:num_retracted_requests_total": value}} for value in [7, 0, 10]]
        self.assertEqual(telemetry.summary()["counter_deltas"]["sglang:num_retracted_requests_total"], "counter_reset")

    def test_nvml_total_free_primary_avoids_subprocess(self):
        fake_nvml = SimpleNamespace(nvmlInit=lambda: None, nvmlDeviceGetHandleByIndex=lambda i: "gpu",
                                    nvmlDeviceGetMemoryInfo=lambda h: SimpleNamespace(total=1000, free=300, used=650),
                                    nvmlDeviceGetUtilizationRates=lambda h: SimpleNamespace(gpu=75),
                                    nvmlDeviceGetPowerUsage=lambda h: 120000)
        telemetry = Telemetry(SimpleNamespace(engine="vllm", get=lambda p: ""), "unused")
        with patch("telemetry.subprocess.run", side_effect=AssertionError("No subprocess expected")), patch("telemetry.importlib.import_module", return_value=fake_nvml):
            sample = telemetry.sample()
        self.assertEqual(sample["gpu_memory_used_bytes"], 700)
        self.assertEqual(sample["gpu_memory_nvml_reported_used_bytes"], 650)
        self.assertEqual(sample["gpu_power_watts"], 120)
        self.assertTrue(telemetry.summary()["primary_memory_evidence_complete"])
        self.assertEqual(telemetry.summary()["sampled_peak_gpu_memory_bytes"], 700)

    def test_smi_fallback_cannot_certify_ceiling(self):
        telemetry = Telemetry(SimpleNamespace(engine="sglang", get=lambda p: ""), "unused")
        process = SimpleNamespace(returncode=0, stdout="500, 96000, 7, 100\n", stderr="")
        with patch("telemetry.subprocess.run", return_value=process), patch("telemetry.importlib.import_module", side_effect=ImportError("NVML missing")):
            sample = telemetry.sample()
        self.assertFalse(sample["gpu_memory_ceiling_evidence"])
        summary = telemetry.summary()
        self.assertIsNone(summary["sampled_peak_gpu_memory_bytes"])
        self.assertEqual(summary["sampled_peak_fallback_gpu_memory_bytes"], 500 * 1024**2)
        self.assertFalse(summary["primary_memory_evidence_complete"])

    def test_partial_nvml_coverage_remains_incomplete(self):
        telemetry = Telemetry(SimpleNamespace(engine="vllm"), "unused")
        telemetry.samples = [{"gpu_memory_source": "nvml_total_minus_free", "gpu_memory_used_bytes": 700},
                             {"gpu_memory_source": "nvidia_smi_used_fallback", "gpu_memory_used_bytes": 600}]
        self.assertEqual(telemetry.summary()["sampled_peak_gpu_memory_bytes"], 700)
        self.assertFalse(telemetry.summary()["primary_memory_evidence_complete"])


if __name__ == "__main__":
    unittest.main()
