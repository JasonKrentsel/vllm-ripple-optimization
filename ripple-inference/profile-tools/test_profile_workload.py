"""CPU integration checks using the real frozen Client and a mocked SSE transport."""
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import profile_workload as controller

BENCH = Path(__file__).resolve().parent.parent / "bench-v2"
Client = controller.load_client(BENCH)


def event(count=None, finish=None, reasoning=True):
    payload = {"choices": [{"index": 0, "delta": {"reasoning_content": "calculate "} if reasoning else {"content": "{}"},
                            "finish_reason": finish}]}
    if count is not None:
        payload["usage"] = {"prompt_tokens": 12, "completion_tokens": count}
    return payload


class SSE:
    def __init__(self, events, gate=None):
        self.events, self.gate = events, gate

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def __iter__(self):
        for payload in self.events:
            yield ("data: " + json.dumps(payload) + "\n").encode()
            yield b"\n"
        if self.gate is not None:
            if not self.gate.wait(2):
                raise TimeoutError("Test controller never released generation")
            yield ("data: " + json.dumps(event(600, "stop", False)) + "\n").encode()
            yield b"\n"
        yield b"data: [DONE]\n"
        yield b"\n"


class ControllerTests(unittest.TestCase):
    def exercise(self, events, post, gate=None, engine="vllm", granularity="graph", trigger_timeout=1):
        test_root = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(dir=test_root) as directory, patch.dict(os.environ, {"PROFILE_TEST_KEY": "secret-value"}):
            assert Path(directory).resolve().is_relative_to(test_root)
            output = Path(directory)
            client = Client("http://127.0.0.1:8000", "ripple", "PROFILE_TEST_KEY", timeout=2, engine=engine)
            request = {"messages": [{"role": "user", "content": "UNCHANGED FIXTURE"}], "max_tokens": 16384}
            transport_requests = []
            def transport(req, timeout):
                transport_requests.append(req)
                return SSE(events, gate)
            with patch("urllib.request.urlopen", transport):
                result = controller.run_controller(client, lambda path, body: post(output, path, body), request, output,
                                                   engine, granularity, trigger_timeout=trigger_timeout,
                                                   generation_timeout=2, secrets=("secret-value",), poll_interval=0.001)
            saved_request = json.loads((output / "generation/request.json").read_text())
            self.assertEqual(saved_request["messages"], request["messages"])
            self.assertEqual(saved_request["max_tokens"], 16384)
            self.assertEqual(saved_request["chat_template_kwargs"], {"clear_thinking": False})
            self.assertTrue(saved_request["stream_options"]["continuous_usage_stats"])
            self.assertEqual(len(transport_requests), 1)
            self.assertFalse(result["speed_ranking_eligible"])
            self.assertNotIn("secret-value", (output / "profile-control.json").read_text())
            return result

    def ordered_capture(self, engine, granularity, expected_steps):
        gate, calls = threading.Event(), []
        def post(out, path, body):
            calls.append(path)
            if path == "/start_profile":
                records = [json.loads(line) for line in (out / "generation/stream.jsonl").read_text().splitlines()]
                self.assertGreaterEqual(records[-1]["event"]["usage"]["completion_tokens"], 512)
                self.assertFalse((out / "generation/response.json").exists())
                self.assertEqual(body.get("max_iterations", body.get("num_steps")), expected_steps)
                if engine == "sglang":
                    self.assertEqual(body["activities"], ["CUDA_PROFILER"])
                    self.assertNotIn("start_step", body)
                gate.set()
            else:
                self.assertTrue((out / "generation/response.json").exists())
            return {"http_status": 200, "body": "secret-value"}
        result = self.exercise([event(100), event(511), event(512)], post, gate, engine, granularity)
        self.assertEqual(calls, ["/start_profile", "/stop_profile"])
        self.assertEqual(result["trigger_status"], "start_accepted")
        self.assertFalse(result["generation_thread_alive"])
        self.assertEqual(result["generation"]["finish_reason"], "stop")

    def test_vllm_graph_capture_order(self):
        self.ordered_capture("vllm", "graph", 64)

    def test_sglang_node_capture_order(self):
        self.ordered_capture("sglang", "node", 16)

    def test_completed_stream_never_triggers_late(self):
        result = self.exercise([event(512, "stop", False)], lambda *args: self.fail("Late profiling call"))
        self.assertEqual(result["cleanup_status"], "not_attempted_no_owned_start")
        self.assertNotEqual(result["trigger_status"], "start_accepted")

    def test_missing_counters_times_out_without_counting_chunks(self):
        gate = threading.Event()
        timer = threading.Timer(0.05, gate.set)
        timer.start()
        result = self.exercise([event(None)] * 600, lambda *args: self.fail("Chunks are not tokens"), gate, trigger_timeout=0.01)
        timer.join()
        self.assertEqual(result["trigger_status"], "threshold_timeout")

    def test_decreasing_counter_prevents_capture(self):
        result = self.exercise([event(400), event(350), event(512), event(600, "stop", False)],
                               lambda *args: self.fail("Bad counter must not trigger"))
        self.assertEqual(result["stream_error"], "Invalid or decreasing cumulative completion counter")
        self.assertFalse(result["control_calls"])

    def test_failed_start_still_attempts_cleanup(self):
        gate, calls = threading.Event(), []
        def post(out, path, body):
            calls.append(path)
            if path == "/start_profile":
                gate.set()
                raise TimeoutError("secret-value reflected by failed control")
            return {"http_status": 500, "body": "Profiling is not in progress. Call /start_profile first."}
        result = self.exercise([event(512)], post, gate)
        self.assertEqual(calls, ["/start_profile", "/stop_profile"])
        self.assertEqual(result["trigger_status"], "start_failed")
        self.assertEqual(result["cleanup_status"], "already_inactive")

    def test_control_auth_and_private_route(self):
        class Reply:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, limit): return b'{"ok":true}'
        class Opener:
            def open(self, req, timeout):
                self.request = req
                return Reply()
        opener = Opener()
        post = controller.PrivateControl("http://127.0.0.1:8000/v1", "private-admin", opener=opener)
        result = post("/start_profile", {"num_steps": 16})
        self.assertEqual(opener.request.full_url, "http://127.0.0.1:8000/start_profile")
        self.assertEqual(opener.request.get_header("Authorization"), "Bearer private-admin")
        self.assertNotIn("private-admin", json.dumps(result))
        for value in ("https://127.0.0.1:8000", "http://example.com", "http://127.0.0.1/other", "http://user:key@127.0.0.1", "http://127.0.0.1?key=oops"):
            with self.assertRaises(ValueError): controller.private_url(value)


if __name__ == "__main__":
    unittest.main()
