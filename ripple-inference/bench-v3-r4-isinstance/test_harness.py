import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error

from fixtures import CODE_TASKS
from ripple_bench import Client, execute_tool, run_code_tests, smoke, sse_events
from telemetry import prometheus_values
from tool_worker import evaluate, validate
from long_context import make_context, template_token_count


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        body = json.dumps({"data": [{"id": "mock"}]}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "response_format" in request:
            text = json.dumps({"status": "ok", "answer": 42, "items": [{"name": "alpha", "enabled": True}, {"name": "beta", "enabled": False}]})
            deltas = [{"content": text}]
            finish = "stop"
        elif request.get("tools") and request["messages"][-1]["role"] != "tool":
            deltas = [{"tool_calls": [{"index": 0, "id": "call_test", "type": "function", "function": {"name": "add_numbers", "arguments": '{"a":23,'}}]},
                      {"tool_calls": [{"index": 0, "function": {"arguments": '"b":19}'}}]}]
            finish = "tool_calls"
        else:
            deltas = [{"reasoning_content": "A short thought."}, {"content": "42" if request.get("tools") else "READY"}]
            finish = "stop"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for delta in deltas:
            data = {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]}
            self.wfile.write(("data: " + json.dumps(data) + "\n\n").encode())
        self.wfile.write(("data: " + json.dumps({"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]}) + "\n\n").encode())
        data = {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 9},
                "metrics": {"speculative_decoding": {"num_spec_steps": 3, "num_draft_tokens": 12, "num_verified_draft_tokens": 10, "num_accepted_draft_tokens": 6}}}
        self.wfile.write(("data: " + json.dumps(data) + "\n\ndata: [DONE]\n\n").encode())
        self.wfile.flush()


class HarnessTests(unittest.TestCase):
    def tempdir(self):
        root = Path(__file__).parent.resolve() / "test-temp"
        root.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=root)
        self.assertEqual(Path(temp.name).resolve().parent, root)
        return temp

    def test_sse_multiline_and_comments(self):
        raw = io.BytesIO(b': keepalive\r\ndata: {"a":\r\ndata: 1}\r\n\r\ndata: [DONE]\n\n')
        self.assertEqual(list(sse_events(raw)), ['{"a":\n1}', '[DONE]'])

    def test_full_smoke_and_token_metrics(self):
        def fake_urlopen(request, timeout):
            handler = object.__new__(Handler)
            handler.send_response = lambda *a: None
            handler.send_header = lambda *a: None
            handler.end_headers = lambda: None
            handler.wfile = io.BytesIO()
            if request.data:
                handler.headers = {"Content-Length": str(len(request.data))}
                handler.rfile = io.BytesIO(request.data)
                handler.do_POST()
            else:
                handler.do_GET()
            return io.BytesIO(handler.wfile.getvalue())
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            with self.tempdir() as temp:
                client = Client("http://127.0.0.1:12345", "mock", timeout=5)
                result = smoke(client, Path(temp), 128)
                self.assertTrue(result["pass"])
                response = json.loads((Path(temp) / "plain/response.json").read_text())
                self.assertEqual(response["metrics"]["completion_tokens"], 9)
                self.assertEqual(response["metrics"]["output_chunk_count"], 2)
                self.assertEqual(response["metrics"]["speculative_decoding"]["num_accepted_draft_tokens"], 6)
                self.assertEqual(response["message"]["reasoning_content"], "A short thought.")

    def test_http_failure_is_an_artifact(self):
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("test failure")):
            with self.tempdir() as temp:
                result = Client("http://127.0.0.1:1", "mock", timeout=1).chat([], temp)
                self.assertIsNotNone(result["metrics"]["error"])
                self.assertTrue((Path(temp) / "response.json").exists())

    def test_tool_execution_correct_solution(self):
        task = CODE_TASKS[0]
        with self.tempdir() as temp:
            root = Path(temp)
            repo = root / "repository"
            repo.mkdir()
            (repo / task["filename"]).write_text("def shipping_cost(weight, zone):\n    if weight == 0: return 0\n    return 5 + 2 * ((weight - 1) // 500) + (7 if zone == 'remote' else 0)\n")
            self.assertTrue(run_code_tests(task, repo, root)["pass"])

    def test_tool_path_escape_rejected(self):
        with self.tempdir() as temp:
            root = Path(temp)
            result = execute_tool({"function": {"name": "write_file", "arguments": json.dumps({"path": "../escape", "content": "bad"})}}, CODE_TASKS[0], root, root)
            self.assertIn("error", result)

    def test_import_and_attribute_escape_rejected(self):
        for code in ["import os\n", "def x():\n return ().__class__\n", "def x():\n return open('/etc/passwd')\n", "def x():\n return __import__('os')\n"]:
            with self.assertRaises(ValueError):
                validate(code)

    def test_mutating_solution_fails(self):
        result = evaluate("def f(x):\n x[0] = 2\n return 2\n", "f", [{"args": [[1]], "expected": 2}], True)
        self.assertFalse(result["pass"])

    def test_prometheus_counter_labels(self):
        values = prometheus_values('# HELP ignored\nvllm:num_requests_running{model_name="x"} 2\nvllm:spec_decode_num_draft_tokens_total{model_name="x"} 32\nother_metric 4\n')
        self.assertEqual(len(values), 2)
        self.assertEqual(values['vllm:num_requests_running{model_name="x"}'], 2)

    def test_long_context_size_and_independence(self):
        class CharacterTokenizer:
            def encode(self, text, **kwargs):
                return [ord(c) for c in text]
            def decode(self, ids, **kwargs):
                return "".join(chr(c) for c in ids)
            def apply_chat_template(self, messages, **kwargs):
                return self.encode("USER:" + messages[0]["content"] + "ASSISTANT:")
        tokenizer = CharacterTokenizer()
        first = make_context(tokenizer, 4096, 123)
        second = make_context(tokenizer, 4096, 456)
        self.assertLessEqual(first["prompt_tokens"], 4096)
        self.assertGreaterEqual(first["prompt_tokens"], 4080)
        self.assertEqual(first["prompt_tokens"], template_token_count(tokenizer, first["messages"]))
        self.assertNotEqual(first["messages"], second["messages"])
        for expected in first["expected"].removeprefix("ANSWER=").split("|"):
            self.assertIn(expected, first["messages"][0]["content"])


if __name__ == "__main__":
    unittest.main()
