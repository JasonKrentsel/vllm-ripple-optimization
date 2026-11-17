import argparse
from collections import namedtuple
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run_cold_stage as cache

HERE = Path(__file__).resolve().parent


def metrics(engine="vllm", active=0, queries=100, process=1):
    names = cache.ACTIVITY[engine]
    lines = [f'{name}{{model_name="ripple"}} {active if index == 0 else 0}' for index, name in enumerate(names)]
    if engine == "vllm":
        lines += [f'vllm:prefix_cache_queries_total{{model_name="ripple"}} {queries}', 'vllm:prefix_cache_hits_total{model_name="ripple"} 0']
    else:
        lines += [f'sglang:prefill_effective_tokens_total{{model_name="ripple",mode="{mode}"}} {queries if mode == "input" else 0}' for mode in ("input", "device_hit", "host_hit", "storage_hit")]
        lines += ['sglang:cache_hit_rate{model_name="ripple"} 0']
    return "\n".join(lines + [f"process_start_time_seconds {process}"]) + "\n"


class FakeHTTP:
    def __init__(self, engine="vllm", active=False, success=True):
        self.engine, self.active, self.success = engine, active, success
        self.calls, self.scrapes = [], 0

    def request(self, path, method="GET", credential="normal"):
        self.calls.append((path, method, credential))
        if path == "/v1/models":
            return {"status": 401 if credential == "none" else 200, "body": "{}"}
        if path == "/metrics":
            self.scrapes += 1
            return {"status": 200, "body": metrics(self.engine, int(self.active), 100 if self.scrapes <= 4 else 110)}
        return {"status": 200, "body": json.dumps({"success": self.success}) if self.engine == "vllm" else "Cache flushed.\nRecorded fake reply."}


class Tests(unittest.TestCase):
    def test_literal_origins(self):
        self.assertEqual(cache.loopback_url("http://127.0.0.1:8000/"), "http://127.0.0.1:8000")
        self.assertEqual(cache.loopback_url("http://[::1]:8000"), "http://[::1]:8000")
        for value in ("http://localhost:8000", "http://example.com:80", "http://127.0.0.2:8000", "http://127.0.0.1", "http://key@127.0.0.1:8000", "http://127.0.0.1:8000/v1", "http://127.0.0.1:8000?x=1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                cache.loopback_url(value)

    def test_bool_is_literal(self):
        for body in ('{"success":false}', '{"success":1}', '{}', 'true', 'oops'):
            self.assertFalse(cache.reset_succeeded("vllm", {"status": 200, "body": body}))
        self.assertTrue(cache.reset_succeeded("vllm", {"status": 200, "body": '{"success":true}'}))
        self.assertFalse(cache.reset_succeeded("sglang", {"status": 400, "body": "Cache flushed.\n"}))

    def test_idle_requires_complete_finite_zero_gauges(self):
        cache.require_idle(cache.parse_metrics(metrics(), "vllm"), "vllm")
        for body in (metrics(active=1), metrics().replace('vllm:num_requests_waiting', 'missing'), metrics().replace('} 0', '} NaN', 1)):
            with self.assertRaises(RuntimeError):
                cache.require_idle(cache.parse_metrics(body, "vllm"), "vllm")

    def test_labels_and_lazy_counter_absence(self):
        snapshot = cache.parse_metrics(metrics("sglang"), "sglang")
        cache.require_idle(snapshot, "sglang")
        change = cache.compare_counters(snapshot, cache.parse_metrics(metrics("sglang") + 'sglang:cached_tokens_total{cache_source="device"} 8\n', "sglang"), "sglang")
        appeared = next(row for row in change if row["coverage"] == "appeared")
        self.assertIsNone(appeared["delta"])

    def run_fake(self, http, mutate=None, stage="general-short-c1"):
        with tempfile.TemporaryDirectory(dir=HERE) as temporary:
            root = Path(temporary)
            plan, prep, run, tokenizer = root / "plan", root / "prep", root / "run", root / "tokenizer"
            for path in (plan, prep, run, tokenizer, prep / "general", prep / "coding", prep / "reasoning-short", prep / "reasoning-long"):
                path.mkdir(parents=True, exist_ok=True)
            (plan / "source-manifest.json").write_text('{}')
            (plan / "audit_prepared.py").write_text('# synthetic auditor\n')
            (run / "inputs.json").write_text('{}')
            files = [prep / "general/prepared-cases.json", prep / "coding/prepared-cases.json", prep / "reasoning-short/prepared-cases.json", prep / "reasoning-long/prepared-cases.json"]
            for index, path in enumerate(files):
                path.write_text(json.dumps([index]))
            for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja"):
                (tokenizer / name).write_text(name)
            (prep / "prepared-audit.json").write_text(json.dumps({"pass": True, "audit_sha256": cache.sha(plan / "audit_prepared.py"), "prepared_sha256": {str(path): cache.sha(path) for path in files}, "tokenizer_sha256": {path.name: cache.sha(path) for path in tokenizer.iterdir()}}))
            if mutate:
                mutate(prep, tokenizer)
            args = argparse.Namespace(root=str(root), plan=str(plan), prepared_dir=str(prep), run_dir=str(run), stage=stage, engine=http.engine,
                                      base_url="http://127.0.0.1:8000", api_key_env="CACHE_TEST_KEY", admin_key_env=None, server_manifest=str(run / "inputs.json"),
                                      settle_seconds=0.1, model="ripple", python="python", bash="bash", tokenizer=str(tokenizer))
            calls = []
            def runner(*args, **kwargs):
                calls.append(args)
                self.assertEqual(kwargs["env"]["TOKENIZER"], str(tokenizer.resolve()))
                return namedtuple("Result", "returncode")(0)
            with patch.dict(os.environ, {"CACHE_TEST_KEY": "fake-secret"}), patch.object(cache, "verify_package"):
                report, out = cache.execute(args, http=http, runner=runner, sleep=lambda seconds: None)
            for path in out.glob("*"):
                if path.is_file():
                    self.assertNotIn("fake-secret", path.read_text())
            return report, calls

    def test_vllm_full_mock_sequence(self):
        http = FakeHTTP()
        report, calls = self.run_fake(http)
        self.assertTrue(report["pass"])
        self.assertEqual(len(calls), 1)
        self.assertIn(("/reset_prefix_cache?reset_running_requests=false&reset_external=false", "POST", "admin"), http.calls)

    def test_sglang_full_mock_sequence(self):
        http = FakeHTTP("sglang")
        report, calls = self.run_fake(http)
        self.assertTrue(report["pass"])
        self.assertIn(("/flush_cache?timeout=0", "POST", "admin"), http.calls)

    def test_active_request_prevents_reset(self):
        http = FakeHTTP(active=True)
        report, calls = self.run_fake(http)
        self.assertFalse(report["pass"])
        self.assertFalse(calls)
        self.assertFalse(any(method == "POST" for _, method, _ in http.calls))

    def test_false_success_prevents_stage(self):
        report, calls = self.run_fake(FakeHTTP(success=False))
        self.assertFalse(report["reset_confirmed"])
        self.assertFalse(calls)

    def test_missing_required_counters_refused(self):
        for engine in ("vllm", "sglang"):
            body = "\n".join(line for line in metrics(engine).splitlines() if not any(name in line for name in cache.COUNTERS[engine]))
            with self.assertRaises(RuntimeError):
                cache.require_idle(cache.parse_metrics(body, engine), engine)

    def test_tokenizer_changes_refused_before_http(self):
        http = FakeHTTP()
        with self.assertRaises(RuntimeError):
            self.run_fake(http, lambda prep, tok: (tok / "chat_template.jinja").write_text("changed"))
        self.assertFalse(http.calls)

    def test_prepared_role_swap_refused_before_http(self):
        def swap(prep, tokenizer):
            a, b = prep / "general/prepared-cases.json", prep / "coding/prepared-cases.json"
            one, two = a.read_bytes(), b.read_bytes()
            a.write_bytes(two)
            b.write_bytes(one)
        http = FakeHTTP()
        with self.assertRaises(RuntimeError):
            self.run_fake(http, swap)
        self.assertFalse(http.calls)

    def test_reflected_credential_is_not_persisted(self):
        class ReflectHTTP(FakeHTTP):
            def request(self, path, method="GET", credential="normal"):
                response = super().request(path, method, credential)
                if path.startswith("/reset_prefix_cache"):
                    response["body"] = '{"success":true,"reflected":"fake-secret"}'
                if path == "/v1/models" and credential == "normal":
                    response["body"] = '{"debug":"Bearer fake-secret"}'
                return response
        report, calls = self.run_fake(ReflectHTTP())
        self.assertTrue(report["pass"])

    def test_counter_disappearance_after_reset_refused(self):
        class MissingHTTP(FakeHTTP):
            def request(self, path, method="GET", credential="normal"):
                response = super().request(path, method, credential)
                if path == "/metrics" and self.scrapes >= 3:
                    response["body"] = "\n".join(line for line in response["body"].splitlines() if 'prefix_cache_' not in line)
                return response
        report, calls = self.run_fake(MissingHTTP())
        self.assertFalse(report["pass"])
        self.assertTrue(report["reset_confirmed"])
        self.assertFalse(calls)

    def test_auditor_revision_mismatch_refused(self):
        def mutate(prep, tokenizer):
            path = prep / "prepared-audit.json"
            value = json.loads(path.read_text())
            value["audit_sha256"] = "0" * 64
            path.write_text(json.dumps(value))
        http = FakeHTTP()
        with self.assertRaises(RuntimeError):
            self.run_fake(http, mutate)
        self.assertFalse(http.calls)

    def test_reflected_exception_is_redacted_in_cli_result(self):
        class ErrorHTTP(FakeHTTP):
            def request(self, *args, **kwargs):
                raise RuntimeError("reflected fake-secret")
        report, calls = self.run_fake(ErrorHTTP())
        self.assertFalse(report["pass"])
        self.assertNotIn("fake-secret", report["error"])

    def test_new_single_stream_schedule_control(self):
        self.assertIn("reasoning-short-c1", cache.STAGES)
        report, calls = self.run_fake(FakeHTTP(), stage="reasoning-short-c1")
        self.assertTrue(report["pass"])
        self.assertEqual(calls[0][0][-1], "reasoning-short-c1")


if __name__ == "__main__":
    unittest.main()
