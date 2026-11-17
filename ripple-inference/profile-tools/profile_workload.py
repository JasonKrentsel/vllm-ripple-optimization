#!/usr/bin/env python3
"""Trace-only controller for an already-running, privately guarded profile server."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import signal
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

FROZEN_HASHES = {
    "ripple_bench.py": "69eeba52ed1f29f41f70ed99a33a7d930c46557a177c9979cd1cd3d09d520880",
    "engine_metrics.py": "dcfa19ab2014f21159f86c31b46087b339310e4a657565bd52321e37fa7e21d2",
}
EXTRA = {"stream_options": {"include_usage": True, "continuous_usage_stats": True},
         "chat_template_kwargs": {"clear_thinking": False}}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")


def private_url(value):
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme != "http" or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Use an HTTP loopback URL without credentials, query or fragment")
    try:
        address = ipaddress.ip_address(parsed.hostname or "")
    except ValueError:
        raise ValueError("Use a literal loopback IP, not a hostname") from None
    if not address.is_loopback or parsed.path.rstrip("/") not in ("", "/v1"):
        raise ValueError("Only a private loopback root or /v1 URL is accepted")
    _ = parsed.port  # Validate the port syntax.
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "Redirect refused", headers, fp)


class PrivateControl:
    def __init__(self, base_url, key, timeout=15, opener=None):
        self.base_url = private_url(base_url)
        self.key, self.timeout = key, timeout
        self.opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def __call__(self, path, body):
        if path not in ("/start_profile", "/stop_profile"):
            raise ValueError("Unsupported control route")
        request = urllib.request.Request(self.base_url + path, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.key},
                                         method="POST")
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                text = response.read(65537)
                status = response.status
        except urllib.error.HTTPError as error:
            text, status = error.read(65537), error.code
        return {"http_status": status, "body": text[:65536].decode("utf-8", errors="replace"),
                "body_truncated": len(text) > 65536}


def load_client(directory):
    directory = Path(directory).resolve()
    for name, digest in FROZEN_HASHES.items():
        if sha(directory / name) != digest:
            raise ValueError("Frozen bench-v2 hash mismatch: " + name)
    sys.path.insert(0, str(directory))
    spec = importlib.util.spec_from_file_location("profile_frozen_ripple_bench", directory / "ripple_bench.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Client


def select_case(prepared, case_id):
    groups = json.loads(Path(prepared).read_text(encoding="utf-8"))
    matches = [group for group in groups if group["id"] == case_id]
    if not matches:
        matches = [group for group in groups if any(r["task"]["id"] == case_id for r in group["requests"])]
    if len(matches) != 1:
        raise ValueError("Case ID must identify exactly one prepared group")
    group = matches[0]
    if group["category"] != "reasoning" or group["concurrency"] != 1 or len(group["requests"]) != 1:
        raise ValueError("Controller requires one prepared concurrency-one reasoning request")
    if not group["requests"][0]["task"]["id"].startswith("reasoning_v2_"):
        raise ValueError("Expected a frozen reasoning-v2 task")
    return group, group["requests"][0]


class StreamTail:
    def __init__(self, path):
        self.path, self.offset, self.pending = Path(path), 0, b""
        self.count = 0
        self.finish_reason = None
        self.error = None
        self.saw_reasoning = False
        self.saw_final_content = False
        self.last_record = None

    def poll(self):
        if not self.path.exists():
            return
        with self.path.open("rb") as stream:
            stream.seek(self.offset)
            chunk = stream.read()
            self.offset += len(chunk)
        self.pending += chunk
        lines = self.pending.split(b"\n")
        self.pending = lines.pop()
        for line in lines:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                event = record["event"]
                self.last_record = record
                if event.get("error"):
                    self.error = "Stream contains a server error"
                count = (event.get("usage") or {}).get("completion_tokens")
                if count is not None:
                    if type(count) is not int or count < self.count:
                        self.error = "Invalid or decreasing cumulative completion counter"
                    else:
                        self.count = count
                for choice in event.get("choices", []):
                    self.finish_reason = choice.get("finish_reason") or self.finish_reason
                    delta = choice.get("delta") or {}
                    self.saw_reasoning |= bool(delta.get("reasoning_content") or delta.get("reasoning"))
                    self.saw_final_content |= bool(delta.get("content") or delta.get("tool_calls"))
            except (ValueError, KeyError, TypeError):
                self.error = "Invalid stream artifact record"


def run_controller(client, post, request, output, engine, granularity="graph", trigger_timeout=300,
                   generation_timeout=900, secrets=(), poll_interval=0.02):
    """Uses frozen Client unchanged; only tails its flushed raw SSE artifact."""
    output = Path(output)
    generation = output / "generation"
    done = threading.Event()
    result = {}
    begun = time.monotonic()
    meta = {"trace_only": True, "speed_ranking_eligible": False, "engine": engine,
            "granularity": granularity, "threshold_completion_tokens": 512,
            "steps": 64 if granularity == "graph" else 16,
            "started_unix": time.time(), "control_calls": [], "trigger_status": "waiting"}

    def redact(value):
        if isinstance(value, str):
            for secret in secrets:
                if secret:
                    value = value.replace(secret, "[REDACTED]")
            return value
        if isinstance(value, dict):
            return {key: redact(item) for key, item in value.items()}
        if isinstance(value, list):
            return [redact(item) for item in value]
        return value

    def persist():
        save(output / "profile-control.json", redact(meta))

    def control(path, body):
        record = {"path": path, "request_body": body, "started_unix": time.time(),
                  "started_monotonic": time.monotonic(), "controller_elapsed_s": time.monotonic() - begun}
        try:
            record.update(post(path, body))
            record["ok"] = 200 <= record["http_status"] < 300
            try:
                parsed = json.loads(record.get("body", ""))
                if isinstance(parsed, dict) and parsed.get("success") is False:
                    record["ok"] = False
            except ValueError:
                pass
        except Exception as error:
            record.update(ok=False, error_type=type(error).__name__, error=str(error))
        record.update(finished_unix=time.time(), finished_monotonic=time.monotonic())
        meta["control_calls"].append(redact(record))
        persist()
        return record

    def generate():
        try:
            result["response"] = client.chat(request["messages"], generation,
                                             max_tokens=request["max_tokens"], temperature=0,
                                             extra=json.loads(json.dumps(EXTRA)))
        except Exception as error:
            result["exception"] = {"type": type(error).__name__, "message": str(error)}
        finally:
            done.set()

    worker = threading.Thread(target=generate, name="profile-generation", daemon=True)
    tail = StreamTail(generation / "stream.jsonl")
    start_attempted = False
    persist()
    worker.start()
    try:
        while not done.is_set():
            tail.poll()
            elapsed = time.monotonic() - begun
            previous_status = meta["trigger_status"]
            if not start_attempted and meta["trigger_status"] == "waiting":
                if tail.error:
                    meta["trigger_status"] = "counter_or_stream_error"
                elif tail.finish_reason or tail.saw_final_content:
                    meta["trigger_status"] = "generation_ended_or_left_reasoning_before_trigger"
                elif elapsed >= trigger_timeout:
                    meta["trigger_status"] = "threshold_timeout"
                elif tail.count >= 512 and tail.saw_reasoning and not done.is_set():
                    start_attempted = True
                    meta.update(trigger_status="attempted", trigger_completion_tokens=tail.count,
                                trigger_observed_unix=time.time(), trigger_stream_elapsed_s=(tail.last_record or {}).get("elapsed_s"),
                                trigger_note="Client observed an unfinished reasoning stream; server may be ahead of SSE delivery.")
                    steps = meta["steps"]
                    body = ({"profile_prefix": "reasoning-c1", "delay_iterations": 0, "max_iterations": steps}
                            if engine == "vllm" else
                            {"activities": ["CUDA_PROFILER"], "num_steps": steps, "with_stack": False,
                             "record_shapes": False, "profile_by_stage": False, "profile_prefix": "reasoning-c1"})
                    reply = control("/start_profile", body)
                    meta["trigger_status"] = "start_accepted" if reply["ok"] else "start_failed"
            if meta["trigger_status"] != previous_status:
                persist()
            if elapsed >= generation_timeout:
                meta["generation_deadline_reached"] = True
                break
            done.wait(poll_interval)
    except KeyboardInterrupt:
        meta["interrupted"] = True
    finally:
        tail.poll()
        if start_attempted:
            reply = control("/stop_profile", {})
            body = reply.get("body", "").lower()
            meta["cleanup_status"] = ("accepted" if reply["ok"] else
                                      "already_inactive" if "not in progress" in body or "not active" in body else "failed_or_unknown")
        else:
            meta["cleanup_status"] = "not_attempted_no_owned_start"
        meta.update(finished_unix=time.time(), generation_thread_alive=worker.is_alive(),
                    last_observed_completion_tokens=tail.count, stream_finish_reason=tail.finish_reason,
                    stream_error=tail.error, generation_exception=result.get("exception"))
        if meta["trigger_status"] == "waiting":
            meta["trigger_status"] = "generation_ended_before_trigger"
        response = result.get("response")
        if response:
            metrics = response["metrics"]
            meta["generation"] = {key: metrics.get(key) for key in ("finish_reason", "completion_tokens", "saw_done", "error")}
        meta["capture_confirmed"] = False
        meta["capture_confirmation_note"] = "HTTP acceptance is not proof of a useful Nsight trace; inspect the report and guard telemetry."
        persist()
    return redact(meta)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("vllm", "sglang"), required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--api-key-env", required=True)
    parser.add_argument("--profile-api-key-env", help="Separate SGLang admin key if configured; defaults to api-key-env")
    parser.add_argument("--prepared", type=Path, required=True)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bench-dir", type=Path, default=Path(__file__).resolve().parent.parent / "bench-v2")
    parser.add_argument("--granularity", choices=("graph", "node"), default="graph")
    parser.add_argument("--max-output-tokens", type=int)
    parser.add_argument("--trigger-timeout", type=float, default=300)
    parser.add_argument("--generation-timeout", type=float, default=900)
    parser.add_argument("--control-timeout", type=float, default=15)
    args = parser.parse_args()
    base = private_url(args.base_url)
    if min(args.trigger_timeout, args.generation_timeout, args.control_timeout) <= 0:
        parser.error("Timeouts must be positive")
    key = os.environ.get(args.api_key_env)
    profile_key = os.environ.get(args.profile_api_key_env or args.api_key_env)
    if not key or not profile_key or any(not value.isascii() or "\r" in value or "\n" in value for value in (key, profile_key)):
        parser.error("Required key environment variable is unset or invalid")
    if args.output.exists() and any(args.output.iterdir()):
        parser.error("Use a fresh empty output directory")
    Client = load_client(args.bench_dir)
    group, prepared_request = select_case(args.prepared, args.case_id)
    request = json.loads(json.dumps(prepared_request))
    original_cap = request["max_tokens"]
    if args.max_output_tokens is not None:
        request["max_tokens"] = args.max_output_tokens
    if request["max_tokens"] < 1 or request["max_tokens"] + request["local_prompt_tokens"] > 131072:
        parser.error("Invalid output cap or total context window")
    args.output.mkdir(parents=True, exist_ok=True)
    save(args.output / "selected-prepared-group.json", group)
    manifest = {"trace_only": True, "speed_ranking_eligible": False, "args": vars(args) | {
                    key: str(value) for key, value in vars(args).items() if isinstance(value, Path)},
                "prepared_sha256": sha(args.prepared), "controller_sha256": sha(__file__),
                "frozen_client_sha256": FROZEN_HASHES, "max_tokens_change": {"original": original_cap, "effective": request["max_tokens"]},
                "request_settings": {"temperature": 0, "extra": EXTRA},
                "request_identity_note": "Matches frozen speed-bench prepared messages and payload settings. Seed metadata was not sent by that runner and is not added here."}
    save(args.output / "manifest.json", manifest)
    # Also prevent redirect/proxy credential forwarding in the unchanged Client.
    urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()))
    client = Client(base, args.model, args.api_key_env, timeout=args.generation_timeout, engine=args.engine)
    post = PrivateControl(base, profile_key, timeout=args.control_timeout)
    def interrupted(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupted)
    meta = run_controller(client, post, request, args.output, args.engine, args.granularity,
                          args.trigger_timeout, args.generation_timeout, (key, profile_key))
    print(json.dumps({key: meta.get(key) for key in ("trace_only", "trigger_status", "cleanup_status", "generation_thread_alive")}, sort_keys=True))
    return 0 if meta["trigger_status"] == "start_accepted" and meta["cleanup_status"] in ("accepted", "already_inactive") and not meta["generation_thread_alive"] and not meta.get("generation_exception") and not (meta.get("generation") or {}).get("error") else 1


if __name__ == "__main__":
    raise SystemExit(main())
