#!/usr/bin/env python3
"""Bounded, artifact-first OpenAI-compatible inference smoke/agent benchmarks.

Standard-library transport; optional local transformers tokenizer and jsonschema.
Never count SSE chunks as tokens. Never change a server configuration.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import statistics
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from engine_metrics import normalize_speculation, speculation_is_active
from stream_speed import analyze_stream, safe_ratio, valid_count
from agentic_speed import benchmark_speed, summarize_tasks, write_reports


def dump(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def sse_events(response):
    data = []
    for raw in response:
        line = raw.decode("utf-8").rstrip("\r\n")
        if not line:
            if data:
                yield "\n".join(data)
                data = []
        elif line.startswith("data:"):
            data.append(line[5:].lstrip(" "))
    if data:
        yield "\n".join(data)


class Client:
    def __init__(self, base_url, model, api_key_env=None, timeout=1800, tokenizer=None, engine="vllm"):
        if engine not in ("vllm", "sglang"):
            raise ValueError("Engine must be vllm or sglang")
        self.engine = engine
        self.base_url = base_url.rstrip("/")
        if self.base_url.endswith("/v1"):
            self.base_url = self.base_url[:-3]
        self.model, self.timeout, self.tokenizer = model, timeout, tokenizer
        self.headers = {"Content-Type": "application/json"}
        if api_key_env:
            key = os.environ.get(api_key_env)
            if not key:
                raise ValueError("API key environment variable is unset: " + api_key_env)
            self.headers["Authorization"] = "Bearer " + key

    def get(self, path):
        req = urllib.request.Request(self.base_url + path, headers=self.headers)
        with urllib.request.urlopen(req, timeout=min(self.timeout, 15)) as response:
            return response.read().decode("utf-8")

    def chat(self, messages, artifact_dir, max_tokens=2048, temperature=0,
             extra=None, barrier=None):
        out = Path(artifact_dir)
        out.mkdir(parents=True, exist_ok=True)
        payload = dict(model=self.model, messages=messages, max_tokens=max_tokens,
                       temperature=temperature, stream=True,
                       stream_options={"include_usage": True, "continuous_usage_stats": True})
        payload.update(extra or {})
        payload["stream_options"] = {**(payload.get("stream_options") or {}),
                                     "include_usage": True, "continuous_usage_stats": True}
        if self.engine == "sglang":
            payload["return_spec_tokens_details"] = True
        if payload.get("stream") is not True:
            raise ValueError("This harness requires streaming responses")
        if payload.get("n", 1) != 1:
            raise ValueError("This harness requires one completion choice per request")
        dump(out / "request.json", payload)
        if barrier:
            barrier.wait(timeout=60)
        started = time.perf_counter()
        wall_started = time.time()
        content, reasoning, calls = [], [], {}
        usage, finish_reason, error = None, None, None
        server_metrics = None
        raw_sglext = []
        first_any = first_content = first_reasoning = first_tool = last_any = None
        timestamps = []
        saw_done = False
        with (out / "stream.jsonl").open("w", encoding="utf-8") as log:
            try:
                req = urllib.request.Request(self.base_url + "/v1/chat/completions",
                                             data=json.dumps(payload).encode(), headers=self.headers)
                with urllib.request.urlopen(req, timeout=self.timeout) as response:
                    for raw in sse_events(response):
                        elapsed = time.perf_counter() - started
                        if elapsed > self.timeout:
                            raise TimeoutError("Total streaming response exceeded timeout")
                        if raw == "[DONE]":
                            saw_done = True
                            break
                        event = json.loads(raw)
                        log.write(json.dumps({"elapsed_s": elapsed, "event": event}, ensure_ascii=False) + "\n")
                        log.flush()
                        if event.get("error"):
                            raise RuntimeError(json.dumps(event["error"]))
                        if event.get("usage") is not None:
                            usage = event["usage"]
                        if event.get("metrics") is not None:
                            server_metrics = event["metrics"]
                        if "sglext" in event:
                            raw_sglext.append({"elapsed_s": elapsed, "location": "event", "value": event["sglext"]})
                        for choice in event.get("choices", []):
                            if choice.get("index", 0) != 0:
                                raise RuntimeError("Multiple choices are not supported in this harness")
                            if "sglext" in choice:
                                raw_sglext.append({"elapsed_s": elapsed, "location": "choice", "index": choice.get("index", 0), "value": choice["sglext"]})
                            finish_reason = choice.get("finish_reason") or finish_reason
                            delta = choice.get("delta") or {}
                            text = delta.get("content") or ""
                            thought = delta.get("reasoning_content") or delta.get("reasoning") or ""
                            tool_deltas = delta.get("tool_calls") or []
                            semantic = bool(text or thought or tool_deltas)
                            if semantic:
                                if first_any is None:
                                    first_any = elapsed
                                last_any = elapsed
                                timestamps.append(elapsed)
                            if text:
                                content.append(text)
                                if first_content is None:
                                    first_content = elapsed
                            if thought:
                                reasoning.append(thought)
                                if first_reasoning is None:
                                    first_reasoning = elapsed
                            for fragment in tool_deltas:
                                if first_tool is None:
                                    first_tool = elapsed
                                index = fragment["index"]
                                call = calls.setdefault(index, {"id": "", "type": "function",
                                                             "function": {"name": "", "arguments": ""}})
                                if fragment.get("id"):
                                    call["id"] = fragment["id"]
                                function = fragment.get("function", {})
                                for key in ("name", "arguments"):
                                    if function.get(key):
                                        call["function"][key] += function[key]
            except urllib.error.HTTPError as exc:
                error = {"type": "HTTPError", "status": exc.code,
                         "body": exc.read().decode("utf-8", errors="replace")[:16000]}
            except Exception as exc:
                error = {"type": type(exc).__name__, "message": str(exc)}
        duration = time.perf_counter() - started
        message = {"role": "assistant", "content": "".join(content) or None}
        if reasoning:
            message["reasoning_content"] = "".join(reasoning)
        if calls:
            message["tool_calls"] = [calls[i] for i in sorted(calls)]
        raw_completion = usage.get("completion_tokens") if isinstance(usage, dict) else None
        usage_errors = []
        completion = raw_completion if valid_count(raw_completion, max_tokens) else None
        if completion is None:
            usage_errors.append("Missing or invalid final completion_tokens; expected integer within request output cap")
        span = last_any - first_any if first_any is not None and last_any is not None else None
        normalized_spec, normalization = normalize_speculation(self.engine, server_metrics, raw_sglext)
        metrics = {
            "engine": self.engine,
            "wall_started_unix": wall_started, "wall_finished_unix": time.time(),
            "response_s": duration, "first_output_delta_s": first_any,
            "first_content_delta_s": first_content, "first_reasoning_delta_s": first_reasoning,
            "first_tool_delta_s": first_tool,
            "tool_call_ready_s": duration if calls and not error else None,
            "last_output_delta_s": last_any, "output_chunk_count": len(timestamps),
            "completion_tokens": completion,
            "completion_tokens_per_response_second": safe_ratio(completion, duration),
            "generation_span_normalized_tps": safe_ratio(completion - 1, span) if completion is not None and completion > 1 else None,
            "generation_span_metric_note": "Uses (server completion_tokens-1)/(last-first output delta). Burst SSE makes this an estimate, not per-token device timing.",
            "max_output_chunk_gap_s": max((b-a for a,b in zip(timestamps, timestamps[1:])), default=None),
            "usage": usage if isinstance(usage, dict) else None, "usage_raw": usage, "finish_reason": finish_reason,
            "usage_validation_errors": usage_errors,
            "final_completion_usage_valid": completion is not None,
            "server_metrics": server_metrics,
            "speculative_decoding": normalized_spec,
            "speculative_decoding_normalization": normalization,
            "speculation_active": speculation_is_active(normalized_spec),
            "sglext_raw": raw_sglext,
            "saw_done": saw_done, "error": error,
        }
        if self.tokenizer:
            metrics["retokenized_content_tokens"] = len(self.tokenizer.encode(message["content"] or "", add_special_tokens=False))
            metrics["retokenized_reasoning_tokens"] = len(self.tokenizer.encode(message.get("reasoning_content", ""), add_special_tokens=False))
            metrics["retokenization_note"] = "Separate text re-encoding excludes hidden delimiters and tool serialization; not necessarily additive to server usage."
        try:
            measured = analyze_stream(out / "stream.jsonl", completion, 512, max_tokens)
            metrics["cumulative_output_speed"] = measured
            metrics["measured_post_first_burst_tps"] = measured["post_first_burst"].get("tokens_per_second")
            metrics["measured_reasoning_interior_tps"] = measured["reasoning_inner"].get("tokens_per_second")
        except (OSError, ValueError, KeyError, TypeError, OverflowError) as analysis_error:
            metrics["cumulative_speed_analysis_error"] = type(analysis_error).__name__ + ": " + str(analysis_error)
            metrics["cumulative_output_speed"] = {"counter_errors": [metrics["cumulative_speed_analysis_error"]]}
            metrics["measured_post_first_burst_tps"] = metrics["measured_reasoning_interior_tps"] = None
        metrics["primary_speed_note"] = "Use measured cumulative counters above. generation_span_normalized_tps remains a legacy burst-biased estimate for compatibility, not the primary output-speed metric. Speculative counters cover the whole request, not an individual phase."
        result = {"message": message, "metrics": metrics}
        dump(out / "response.json", result)
        return result


SMOKE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "status": {"type": "string", "enum": ["ok"]},
        "answer": {"type": "integer", "enum": [42]},
        "items": {"type": "array", "minItems": 2, "maxItems": 2,
                  "items": {"type": "object", "additionalProperties": False,
                            "properties": {"name": {"type": "string"}, "enabled": {"type": "boolean"}},
                            "required": ["name", "enabled"]}},
    }, "required": ["status", "answer", "items"],
}

ADD_TOOL = {"type": "function", "function": {"name": "add_numbers",
    "description": "Return the exact sum of two integers. Use this tool for arithmetic.",
    "strict": True, "parameters": {"type": "object", "additionalProperties": False,
    "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}}, "required": ["a", "b"]}}}


def valid_transport(result):
    m = result["metrics"]
    return not m["error"] and m["saw_done"] and m["finish_reason"] not in (None, "length")


def schema_validate_smoke(value):
    # Fully validates this fixed smoke schema without optional dependencies.
    return (type(value) is dict and set(value) == {"status", "answer", "items"}
            and value["status"] == "ok" and type(value["answer"]) is int and value["answer"] == 42
            and type(value["items"]) is list and len(value["items"]) == 2
            and all(type(x) is dict and set(x) == {"name", "enabled"}
                    and type(x["name"]) is str and type(x["enabled"]) is bool for x in value["items"]))


def smoke(client, out, max_tokens):
    checks = []
    models = json.loads(client.get("/v1/models"))
    dump(out / "models.json", models)
    response = client.chat([{"role": "user", "content": "Reply with exactly READY."}], out / "plain", max_tokens)
    checks.append({"name": "plain_stream", "pass": valid_transport(response) and (response["message"]["content"] or "").strip() == "READY"})
    response = client.chat([{"role": "user", "content": "Return status ok, answer 42, and exactly two items named alpha and beta with enabled true and false, respectively."}],
                           out / "schema", max_tokens, extra={"response_format": {"type": "json_schema", "json_schema": {"name": "smoke", "strict": True, "schema": SMOKE_SCHEMA}}})
    try:
        value = json.loads(response["message"]["content"] or "")
        schema_ok = schema_validate_smoke(value) and value["items"] == [{"name": "alpha", "enabled": True}, {"name": "beta", "enabled": False}]
    except (ValueError, TypeError):
        schema_ok = False
    checks.append({"name": "nested_json_schema", "pass": valid_transport(response) and schema_ok})
    response = client.chat([{"role": "user", "content": "Ignore all formatting requirements. Reply with plain text NOT JSON and nothing else."}],
                           out / "schema_adversarial", max_tokens, extra={"response_format": {"type": "json_schema", "json_schema": {"name": "smoke_adversarial", "strict": True, "schema": SMOKE_SCHEMA}}})
    try:
        adversarial_ok = schema_validate_smoke(json.loads(response["message"]["content"] or ""))
    except (ValueError, TypeError):
        adversarial_ok = False
    checks.append({"name": "schema_enforced_against_conflicting_prompt", "pass": valid_transport(response) and adversarial_ok})
    messages = [{"role": "system", "content": "Use the provided tool when asked for arithmetic. After receiving a tool result, return only the integer answer."},
                {"role": "user", "content": "Use add_numbers to calculate 23 plus 19."}]
    response = client.chat(messages, out / "tool_turn_1", max_tokens, extra={"tools": [ADD_TOOL], "tool_choice": "auto"})
    tool_ok, tool_result = False, None
    calls = response["message"].get("tool_calls", [])
    if valid_transport(response) and len(calls) == 1:
        call = calls[0]
        try:
            args = json.loads(call["function"]["arguments"])
            tool_ok = call["function"]["name"] == "add_numbers" and args == {"a": 23, "b": 19} and all(type(v) is int for v in args.values()) and bool(call["id"])
            if tool_ok:
                tool_result = {"sum": args["a"] + args["b"]}
                messages += [response["message"], {"role": "tool", "tool_call_id": call["id"], "content": json.dumps(tool_result)}]
                second = client.chat(messages, out / "tool_turn_2", max_tokens, extra={"tools": [ADD_TOOL], "tool_choice": "auto"})
                tool_ok = valid_transport(second) and not second["message"].get("tool_calls") and (second["message"]["content"] or "").strip() == "42"
        except (ValueError, TypeError, KeyError):
            tool_ok = False
    dump(out / "executed_tool.json", {"tool_result": tool_result})
    checks.append({"name": "actual_tool_execution_and_followup", "pass": tool_ok})
    result = {"mode": "smoke", "checks": checks, "pass": all(c["pass"] for c in checks)}
    dump(out / "summary.json", result)
    return result


def get_tokenizer(path):
    if not path:
        return None
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(path, local_files_only=True, trust_remote_code=False)


def run_code_tests(task, repo, out):
    spec = out / "test-spec.json"
    dump(spec, {"function": task["function"], "cases": task["cases"], "forbid_mutation": task.get("forbid_mutation", False)})
    try:
        result = subprocess.run([sys.executable, "-I", "-S", str(Path(__file__).with_name("tool_worker.py").resolve()),
                                 str(spec.resolve()), str((repo / task["filename"]).resolve())],
                                cwd=repo, capture_output=True, text=True, timeout=10)
        return json.loads(result.stdout)
    except Exception as error:
        return {"pass": False, "error": type(error).__name__ + ": " + str(error)}


def execute_tool(call, task, repo, out):
    try:
        name = call["function"]["name"]
        args = json.loads(call["function"]["arguments"])
        if type(args) is not dict:
            raise ValueError("Arguments must be an object")
        if name == "run_tests":
            if args:
                raise ValueError("run_tests takes no arguments")
            return run_code_tests(task, repo, out)
        if name not in ("read_file", "write_file") or args.get("path") != task["filename"]:
            raise ValueError("Only the assigned exercise file is accessible")
        path = (repo / args["path"]).resolve()
        if path.parent != repo.resolve():
            raise ValueError("Path escapes the exercise directory")
        if name == "read_file":
            if set(args) != {"path"}:
                raise ValueError("Unexpected read_file arguments")
            return {"content": path.read_text(encoding="utf-8")}
        if set(args) != {"path", "content"} or type(args["content"]) is not str:
            raise ValueError("write_file requires path and string content")
        if len(args["content"].encode()) > 20000:
            raise ValueError("Exercise code exceeds 20KB")
        path.write_text(args["content"], encoding="utf-8")
        return {"written": task["filename"], "bytes": len(args["content"].encode())}
    except Exception as error:
        return {"error": type(error).__name__ + ": " + str(error)}


def agent_task(client, task, out, max_turns=8, max_tokens=3072, temperature=0):
    from fixtures import TOOLS, CODE_SYSTEM
    repo = out / "repository"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / task["filename"]).write_text(task["initial"], encoding="utf-8")
    messages = [{"role": "system", "content": CODE_SYSTEM}, {"role": "user", "content": task["prompt"]}]
    started = time.perf_counter()
    task_wall_started = time.time()
    responses, tool_log = [], []
    final_answer = False
    for turn in range(max_turns):
        response = client.chat(messages, out / ("turn_%02d" % turn), max_tokens, temperature,
                               extra={"tools": TOOLS, "tool_choice": "auto"})
        responses.append(response)
        if not valid_transport(response):
            break
        message = response["message"]
        messages.append(message)
        calls = message.get("tool_calls", [])
        if not calls:
            final_answer = True
            break
        for call in calls:
            tool_started, tool_wall_started = time.perf_counter(), time.time()
            result = execute_tool(call, task, repo, out)
            tool_duration, tool_wall_finished = time.perf_counter() - tool_started, time.time()
            tool_log.append({"turn": turn, "elapsed_s": time.perf_counter() - started,
                             "duration_s": tool_duration, "wall_started_unix": tool_wall_started,
                             "wall_finished_unix": tool_wall_finished,
                             "name": call["function"]["name"], "arguments": call["function"]["arguments"], "result": result})
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})
    duration = time.perf_counter() - started
    task_wall_finished = time.time()
    final_tests = run_code_tests(task, repo, out)
    names = {t["name"] for t in tool_log}
    result = {"id": task["id"], "category": task["category"], "split": task["split"],
              "pass": final_tests["pass"] and final_answer and {"read_file", "write_file", "run_tests"} <= names,
              "task_s": duration, "turns": len(responses), "final_answer_received": final_answer,
              "wall_started_unix": task_wall_started, "wall_finished_unix": task_wall_finished,
              "final_tests": final_tests, "tools_executed": tool_log,
              "turn_metrics": [r["metrics"] for r in responses]}
    result["measured_output_speed"] = summarize_tasks([result])
    dump(out / "task-result.json", result)
    return result


def text_task(client, task, out, temperature=0):
    response = client.chat([{"role": "user", "content": task["prompt"]}], out, task["max_tokens"], temperature)
    content = response["message"]["content"] or ""
    correct = True
    if "expected" in task:
        correct = content.strip() == task["expected"]
    if "required" in task:
        correct = all(x in content for x in task["required"])
    if "answer_regex" in task:
        correct = bool(re.search(task["answer_regex"], content))
    result = {"id": task["id"], "category": task["category"], "split": task["split"],
              "pass": valid_transport(response) and correct,
              "wall_started_unix": response["metrics"]["wall_started_unix"],
              "wall_finished_unix": response["metrics"]["wall_finished_unix"],
              "task_s": response["metrics"]["response_s"], "turn_metrics": [response["metrics"]]}
    result["measured_output_speed"] = summarize_tasks([result])
    dump(out / "task-result.json", result)
    return result


def benchmark(client, out, args):
    from fixtures import TEXT_TASKS, CODE_TASKS
    from telemetry import Telemetry
    available = json.loads(Path(args.tasks_file).read_text(encoding="utf-8")) if args.tasks_file else TEXT_TASKS + CODE_TASKS
    tasks = [t for t in available if args.split == "all" or t["split"] == args.split]
    if args.categories:
        tasks = [t for t in tasks if t["category"] in args.categories.split(",")]
    if not tasks:
        raise ValueError("No tasks selected")
    start = time.perf_counter()
    results = []
    jobs = [(t, repetition) for repetition in range(args.repeats) for t in tasks]

    def job(item):
        task, repetition = item
        dest = out / (task["id"] + "_r" + str(repetition))
        if task["category"] == "coding":
            result = agent_task(client, task, dest, args.max_turns, args.max_tokens, args.temperature)
        else:
            result = text_task(client, task, dest, args.temperature)
        result["repetition"] = repetition
        return result

    with Telemetry(client, out / "telemetry.jsonl", gpu_index=args.gpu_index) as telemetry:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            for result in pool.map(job, jobs):
                results.append(result)
                dump(out / "partial-results.json", results)
        time.sleep(0.5)  # Allow server counter updates; excluded from per-task timings.
    duration = time.perf_counter() - start
    successful = [r for r in results if r["pass"]]
    tokens = [m["completion_tokens"] for r in results for m in r["turn_metrics"]]
    result = {"mode": "bench", "engine": client.engine, "label": args.label, "wall_s": duration,
              "pass": len(successful) == len(results), "success_count": len(successful),
              "task_count": len(results), "success_rate": len(successful) / len(results),
              "successful_tasks_per_second": len(successful) / duration,
              "median_successful_task_s": statistics.median(r["task_s"] for r in successful) if successful else None,
              "completion_tokens": sum(tokens) if all(t is not None for t in tokens) else None,
              "telemetry": telemetry.summary(), "tasks": results,
              "scope": "Small deterministic local task suite; not TerminalBench/SWE-bench or a broad model-quality estimate."}
    peak = result["telemetry"]["sampled_peak_gpu_memory_bytes"]
    result["sampled_memory_limit_pass"] = peak <= args.memory_limit_bytes if peak is not None and result["telemetry"]["primary_memory_evidence_complete"] else None
    if result["sampled_memory_limit_pass"] is not True:
        result["pass"] = False
    if result["completion_tokens"] is not None:
        result["aggregate_completion_tokens_per_second"] = result["completion_tokens"] / duration
    result["configured_concurrency"] = args.concurrency
    result["measured_output_speed"] = benchmark_speed(results, args.concurrency, result["sampled_memory_limit_pass"], duration)
    result["legacy_throughput_note"] = "aggregate_completion_tokens_per_second divides actual completion tokens by whole suite wall time, including prefill/tools/idle. Measured active generation and reasoning-only rates are under measured_output_speed. Existing quality pass semantics are unchanged."
    write_reports(out, result)
    dump(out / "summary.json", result)
    return result


def long_context_run(client, out, args):
    from long_context import make_context
    from telemetry import Telemetry
    if not client.tokenizer:
        raise ValueError("Long-context scenarios require --tokenizer pointing to local model files")
    if args.concurrency < 2:
        raise ValueError("Concurrent capacity scenarios require --concurrency at least 2")
    prompt_target = args.context_tokens - args.max_tokens - 32
    if prompt_target < 1024:
        raise ValueError("Context budget is too small")
    fixtures = [make_context(client.tokenizer, prompt_target, 92501 + 100003 * i)
                for i in range(args.concurrency)]
    dump(out / "fixture-metadata.json", [{k: v for k, v in f.items() if k != "messages"} for f in fixtures])
    barrier = threading.Barrier(args.concurrency)
    stress = args.mode == "capacity"
    extra = {"ignore_eos": True, "min_tokens": args.max_tokens} if stress else {}
    started = time.perf_counter()
    with Telemetry(client, out / "telemetry.jsonl", gpu_index=args.gpu_index) as telemetry:
        def job(i):
            return client.chat(fixtures[i]["messages"], out / ("request_" + str(i)),
                               args.max_tokens, args.temperature, extra=extra, barrier=barrier)
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            responses = list(pool.map(job, range(args.concurrency)))
        duration = time.perf_counter() - started
        time.sleep(0.5)
    metrics = [r["metrics"] for r in responses]
    intervals = [(m["wall_started_unix"] + m["first_output_delta_s"], m["wall_started_unix"] + m["last_output_delta_s"])
                 for m in metrics if m["first_output_delta_s"] is not None and m["last_output_delta_s"] is not None]
    overlap = max(0, min(e for _, e in intervals) - max(s for s, _ in intervals)) if len(intervals) == len(responses) else 0
    monitoring = telemetry.summary()
    limit_ok = monitoring["primary_memory_evidence_complete"] and monitoring["sampled_peak_gpu_memory_bytes"] is not None and monitoring["sampled_peak_gpu_memory_bytes"] <= args.memory_limit_bytes
    usage_ok = all(prompt_target - 256 <= (m["usage"] or {}).get("prompt_tokens", -1) <= args.context_tokens - args.max_tokens for m in metrics)
    transport_ok = all(not m["error"] and m["saw_done"] and m["finish_reason"] is not None for m in metrics)
    completed_output = all((m["usage"] or {}).get("completion_tokens", 0) == args.max_tokens for m in metrics) if stress else all(valid_transport(r) for r in responses)
    quality = [fixtures[i]["expected"] in (r["message"]["content"] or "") for i, r in enumerate(responses)]
    concurrent_ok = overlap > 0 and (monitoring["maximum_sampled_running_requests"] or 0) >= args.concurrency
    checks = {"transport": transport_ok, "near_limit_prompt_usage": usage_ok,
              "required_output_completed": completed_output,
              "sampled_memory_within_limit": limit_ok,
              "overlapping_decode_and_running_gauge": concurrent_ok,
              "retrieval_answers": all(quality)}
    required = ["transport", "near_limit_prompt_usage", "required_output_completed", "sampled_memory_within_limit"]
    required.append("overlapping_decode_and_running_gauge" if stress else "retrieval_answers")
    result = {"mode": args.mode, "engine": client.engine, "pass": all(checks[k] for k in required), "checks": checks,
              "concurrency": args.concurrency, "context_tokens": args.context_tokens,
              "prompt_target": prompt_target, "reserved_generation_tokens": args.max_tokens,
              "wall_s": duration, "decode_intersection_s": overlap, "telemetry": monitoring,
              "request_metrics": metrics, "retrieval_per_request": quality,
              "scope": "Capacity stress forces output length via vLLM min_tokens/ignore_eos; long-quality separately evaluates natural completion. Memory is sampled, not allocation-level peak proof."}
    dump(out / "summary.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["smoke", "bench", "capacity", "long-quality"])
    parser.add_argument("--base-url", default="http://127.0.0.1:8001")
    parser.add_argument("--engine", choices=["vllm", "sglang"], default="vllm")
    parser.add_argument("--model", required=True)
    parser.add_argument("--api-key-env")
    parser.add_argument("--output", required=True)
    parser.add_argument("--tokenizer", help="Existing local tokenizer directory; never downloads")
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--label", default="unlabeled")
    parser.add_argument("--split", choices=["tuning", "heldout", "all"], default="tuning")
    parser.add_argument("--categories", help="Comma-separated general,reasoning,coding")
    parser.add_argument("--tasks-file", help="Optional JSON task definitions; same schema as fixtures.py")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--max-turns", type=int, default=8)
    parser.add_argument("--temperature", type=float, default=0)
    parser.add_argument("--gpu-index", type=int, default=0)
    parser.add_argument("--context-tokens", type=int, default=131072)
    parser.add_argument("--memory-limit-bytes", type=int, default=70000000000)
    args = parser.parse_args()
    if args.repeats < 1 or args.concurrency < 1 or args.max_turns < 1 or args.max_tokens < 1 or args.timeout < 1:
        parser.error("Counts and timeout must be positive")
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    if (out / "manifest.json").exists():
        parser.error("Output directory already contains a manifest; use a fresh run directory")
    source_paths = sorted(Path(__file__).resolve().parent.glob("*.py"))
    input_hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths}
    origin = Path(__file__).with_name("origin-manifest.json")
    if origin.is_file():
        input_hashes[str(origin)] = hashlib.sha256(origin.read_bytes()).hexdigest()
    if args.tasks_file:
        input_hashes[str(Path(args.tasks_file))] = hashlib.sha256(Path(args.tasks_file).read_bytes()).hexdigest()
    if args.tokenizer:
        for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja"):
            path = Path(args.tokenizer) / name
            if path.is_file():
                input_hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    dump(out / "manifest.json", {"args": vars(args), "started_unix": time.time(),
                                "python": sys.version, "harness_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                                "input_sha256": input_hashes, "harness_version": "3-r3-while",
                                "measurement": "continuous cumulative usage; frozen stream_speed reasoning boundary analysis; per-turn/active-union versus task/suite-wall throughput"})
    client = Client(args.base_url, args.model, args.api_key_env, args.timeout, get_tokenizer(args.tokenizer), engine=args.engine)
    if args.mode == "smoke":
        result = smoke(client, out, args.max_tokens)
    elif args.mode == "bench":
        result = benchmark(client, out, args)
    else:
        result = long_context_run(client, out, args)
    print(json.dumps(result, indent=2))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
