"""Local CPU-only tests. Responses are scripted; no inference is performed."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bench"))
from ripple_bench import agent_task
from capacity_evidence import audit


class ScriptedClient:
    def __init__(self, task, reference):
        self.task, self.reference, self.turn = task, reference, 0

    def chat(self, messages, output, *args, **kwargs):
        if self.turn:
            tool_result = json.loads(messages[-1]["content"])
            if self.turn == 1:
                assert tool_result["content"] == self.task["initial"]
            elif self.turn == 2:
                assert tool_result["written"] == self.task["filename"]
            else:
                assert tool_result["pass"] is True
        operations = [("read_file", {"path": self.task["filename"]}),
                      ("write_file", {"path": self.task["filename"], "content": self.reference}),
                      ("run_tests", {})]
        message = {"role": "assistant", "content": None}
        if self.turn < len(operations):
            name, arguments = operations[self.turn]
            message["tool_calls"] = [{"id": "mock_" + str(self.turn), "type": "function",
                                      "function": {"name": name, "arguments": json.dumps(arguments)}}]
            finish = "tool_calls"
        else:
            message["content"] = "Implemented and verified."
            finish = "stop"
        self.turn += 1
        return {"message": message, "metrics": {"error": None, "saw_done": True, "finish_reason": finish}}


class ExpandedTests(unittest.TestCase):
    def tempdir(self):
        root = HERE / "test-temp"
        root.mkdir(exist_ok=True)
        result = tempfile.TemporaryDirectory(dir=root)
        self.assertEqual(Path(result.name).resolve().parent, root.resolve())
        return result

    def test_real_tool_loops_all_code_fixtures(self):
        tasks = json.loads((HERE / "tasks.json").read_text(encoding="utf-8"))
        references = json.loads((HERE / "reference-solutions.json").read_text(encoding="utf-8"))
        for task in tasks:
            if task["category"] != "coding":
                continue
            with self.subTest(task=task["id"]), self.tempdir() as directory:
                client = ScriptedClient(task, references[task["id"]])
                result = agent_task(client, task, Path(directory))
                self.assertTrue(result["pass"])
                self.assertEqual(result["turns"], 4)
                self.assertEqual([tool["name"] for tool in result["tools_executed"]], ["read_file", "write_file", "run_tests"])

    def sample_summary(self):
        return {"pass": True, "concurrency": 2,
                "request_metrics": [{"wall_started_unix": 100, "first_output_delta_s": 10, "last_output_delta_s": 30,
                                     "usage": {"prompt_tokens": 126944, "completion_tokens": 4096}},
                                    {"wall_started_unix": 100, "first_output_delta_s": 20, "last_output_delta_s": 40,
                                     "usage": {"prompt_tokens": 126944, "completion_tokens": 4096}}],
                "telemetry": {"counter_deltas": {"vllm:num_preemptions_total": 0}}}

    def test_correlated_overlap(self):
        result = audit(self.sample_summary(), [{"wall_unix": 125, "server": {"vllm:num_requests_running": 2}}])
        self.assertTrue(result["strict_sampled_overlap_gate_pass"])
        self.assertEqual(result["decode_intersection_unix"], [120, 130])

    def test_running_peak_outside_overlap_is_insufficient(self):
        result = audit(self.sample_summary(), [{"wall_unix": 115, "server": {"vllm:num_requests_running": 2}},
                                              {"wall_unix": 125, "server": {"vllm:num_requests_running": 1}}])
        self.assertFalse(result["strict_sampled_overlap_gate_pass"])

    def test_preemption_or_reset_or_missing_is_not_zero(self):
        for counter in [{"vllm:num_preemptions_total": 1}, {"vllm:num_preemptions_total": "counter_reset"}, {}]:
            summary = copy.deepcopy(self.sample_summary())
            summary["telemetry"]["counter_deltas"] = counter
            result = audit(summary, [{"wall_unix": 125, "server": {"vllm:num_requests_running": 2}}])
            self.assertFalse(result["strict_sampled_overlap_gate_pass"])

    def test_queued_streams_do_not_overlap(self):
        summary = self.sample_summary()
        summary["request_metrics"][1]["first_output_delta_s"] = 31
        result = audit(summary, [{"wall_unix": 125, "server": {"vllm:num_requests_running": 2}}])
        self.assertFalse(result["strict_sampled_overlap_gate_pass"])


if __name__ == "__main__":
    unittest.main()
