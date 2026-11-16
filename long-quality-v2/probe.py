"""Prepare or run a bounded long-context final-answer quality probe.

prepare uses only existing local tokenizer files. run sends inference requests
only to an existing endpoint; it never starts, stops, or changes a server.
"""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bench-v2"))
from ripple_bench import Client, dump, get_tokenizer
from telemetry import Telemetry
from engine_metrics import speculation_is_active
from quality_fixtures import DEFINITIONS, TEMPLATE_KWARGS, count_prompt, make_fixture


def strict_answer(content, expected):
    # Reject duplicate JSON keys, Markdown fences, extra fields, wrong types,
    # reasoning-only answers, or correct values embedded in a longer essay.
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    try:
        parsed = json.loads(content or "", object_pairs_hook=object_pairs)
    except (ValueError, TypeError):
        return False
    return (type(parsed) is dict and set(parsed) == set(expected)
            and all(type(parsed[key]) is type(value) and parsed[key] == value for key, value in expected.items()))


def assess(fixture, response, require_active_speculation=True):
    metrics, message = response["metrics"], response["message"]
    usage = metrics.get("usage") or {}
    prompt, completion = usage.get("prompt_tokens"), usage.get("completion_tokens")
    count_types_ok = type(prompt) is int and type(completion) is int
    count_ok = (count_types_ok and fixture["prompt_target_tokens"] - 256 <= prompt <= fixture["context_tokens"] - fixture["max_tokens"]
                and 0 <= completion <= fixture["max_tokens"] and prompt + completion <= fixture["context_tokens"])
    exact_final = strict_answer(message.get("content"), fixture["expected"])
    speculation = metrics.get("speculative_decoding") or {}
    active = speculation_is_active(speculation)
    transport = not metrics.get("error") and metrics.get("saw_done") and metrics.get("finish_reason") is not None
    if not transport:
        status, reason = "error", "Transport or server error"
    elif metrics["finish_reason"] == "length":
        status, reason = "inconclusive", "Output reserve exhausted; no correctness claim from partial final or reasoning"
    elif metrics["finish_reason"] != "stop":
        status, reason = "error", "Unexpected finish reason for a final-answer task"
    elif not count_types_ok:
        status, reason = "inconclusive", "Server token usage unavailable"
    elif not count_ok:
        status, reason = "invalid", "Actual prompt/output usage does not satisfy fixture window"
    elif not exact_final:
        status, reason = "fail", "Completed final answer does not exactly match required JSON values and types"
    elif require_active_speculation and active is not True:
        status, reason = "inconclusive", "Correct answer but active speculation not established"
    else:
        status, reason = "pass", "Complete exact final answer within token window"
    return {"id": fixture["id"], "kind": fixture["kind"], "split": fixture["split"],
            "status": status, "reason": reason, "strict_final_answer_matches": exact_final,
            "actual_token_window_pass": bool(count_ok), "speculation_active": active,
            "local_prompt_tokens": fixture["local_prompt_tokens"], "server_prompt_tokens": prompt,
            "server_completion_tokens": completion,
            "server_reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "speculative_decoding": speculation or None, "metrics": metrics}


def hashes(paths):
    result = {}
    for path in paths:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        result[str(path)] = digest.hexdigest()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare", "run"])
    parser.add_argument("--tokenizer", required=True, help="Existing local tokenizer; no downloads")
    parser.add_argument("--output", required=True)
    parser.add_argument("--split", choices=["tuning", "heldout", "all"], default="tuning")
    parser.add_argument("--fixtures", help="Prepared fixtures.json, required for run")
    parser.add_argument("--context-tokens", type=int, default=131072)
    parser.add_argument("--max-tokens", type=int, default=8192)
    parser.add_argument("--margin-tokens", type=int, default=128)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--engine", choices=["vllm", "sglang"], default="vllm")
    parser.add_argument("--model", default="ripple")
    parser.add_argument("--api-key-env")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--concurrency", type=int, choices=[1, 2], default=2)
    parser.add_argument("--structured", action="store_true", help="Constrain final answer using JSON schema; contains no expected values")
    parser.add_argument("--observe-speculation", action="store_true", help="Do not require active counters; use for matched speculation-off runs")
    parser.add_argument("--gpu-index", type=int, default=0)
    parser.add_argument("--memory-limit-bytes", type=int, default=70000000000)
    parser.add_argument("--label", default="long-quality")
    args = parser.parse_args()
    if args.timeout < 1 or args.memory_limit_bytes < 1:
        parser.error("Timeout and memory limit must be positive")
    if args.mode == "run" and not args.fixtures:
        parser.error("run requires --fixtures from a CPU prepare step")
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        parser.error("Use a fresh empty output directory")
    out.mkdir(parents=True, exist_ok=True)
    tokenizer_path = Path(args.tokenizer)
    tokenizer_files = [p for name in ["tokenizer.json", "tokenizer_config.json", "chat_template.jinja", "special_tokens_map.json"]
                       if (p := tokenizer_path / name).is_file()]
    harness_paths = list((HERE.parent / "bench-v2").glob("*.py")) + list(HERE.glob("*.py"))
    manifest = {"args": vars(args), "started_unix": time.time(), "python": sys.version,
                "source_sha256": hashes(harness_paths), "tokenizer_sha256": hashes(tokenizer_files),
                "chat_template_kwargs": TEMPLATE_KWARGS}
    dump(out / "manifest.json", manifest)
    tokenizer = get_tokenizer(args.tokenizer)
    if args.mode == "prepare":
        fixtures = [make_fixture(tokenizer, definition, args.context_tokens, args.max_tokens, args.margin_tokens)
                    for definition in DEFINITIONS if args.split == "all" or definition["split"] == args.split]
        dump(out / "fixtures.json", fixtures)
        metadata = [{key: value for key, value in fixture.items() if key != "messages"} for fixture in fixtures]
        dump(out / "fixture-metadata.json", metadata)
        print(json.dumps(metadata, indent=2))
        return 0
    fixture_path = Path(args.fixtures)
    available = json.loads(fixture_path.read_text(encoding="utf-8"))
    fixtures = [fixture for fixture in available if args.split == "all" or fixture["split"] == args.split]
    if not fixtures:
        raise ValueError("No fixtures selected")
    manifest["fixtures_sha256"] = hashes([fixture_path])
    # Prepared token bounds are authoritative; avoid silently overriding with
    # defaults from the run command. Recount with this exact local tokenizer.
    for fixture in fixtures:
        actual = count_prompt(tokenizer, fixture["messages"])
        if actual != fixture["local_prompt_tokens"] or fixture["chat_template_kwargs"] != TEMPLATE_KWARGS:
            raise ValueError("Prepared fixture/tokenizer/template mismatch")
        if fixture["context_tokens"] > 131072 or actual + fixture["max_tokens"] > fixture["context_tokens"]:
            raise ValueError("Prepared fixture exceeds supported total context")
    manifest["effective_fixture_budgets"] = [{key: f[key] for key in ("id", "context_tokens", "max_tokens", "local_prompt_tokens")} for f in fixtures]
    dump(out / "manifest.json", manifest)
    dump(out / "fixture-metadata.json", [{key: value for key, value in f.items() if key != "messages"} for f in fixtures])
    client = Client(args.base_url, args.model, args.api_key_env, args.timeout, tokenizer, engine=args.engine)
    results = []
    started = time.perf_counter()
    with Telemetry(client, out / "telemetry.jsonl", gpu_index=args.gpu_index) as telemetry:
        # Launch bounded pairs, not an unbounded pool with a reusable barrier.
        for start in range(0, len(fixtures), args.concurrency):
            group = fixtures[start:start + args.concurrency]
            barrier = threading.Barrier(len(group))
            def job(fixture):
                extra = {"chat_template_kwargs": dict(TEMPLATE_KWARGS)}
                if args.structured:
                    extra["response_format"] = {"type": "json_schema", "json_schema": {"name": "quality_" + fixture["kind"], "strict": True, "schema": fixture["schema"]}}
                response = client.chat(fixture["messages"], out / fixture["id"], max_tokens=fixture["max_tokens"],
                                       temperature=0, extra=extra, barrier=barrier)
                result = assess(fixture, response, not args.observe_speculation)
                dump(out / fixture["id"] / "quality-result.json", result)
                return result
            with concurrent.futures.ThreadPoolExecutor(max_workers=len(group)) as pool:
                results += list(pool.map(job, group))
            dump(out / "partial-results.json", results)
            peak = telemetry.summary()["sampled_peak_gpu_memory_bytes"]
            if peak is not None and peak > args.memory_limit_bytes:
                break
        time.sleep(0.5)
    monitoring = telemetry.summary()
    peak = monitoring["sampled_peak_gpu_memory_bytes"]
    memory_ok = peak <= args.memory_limit_bytes if peak is not None and monitoring["primary_memory_evidence_complete"] else None
    summary = {"mode": "long-quality", "engine": args.engine, "label": args.label, "structured": args.structured,
               "pass": len(results) == len(fixtures) and all(r["status"] == "pass" for r in results) and memory_ok is True,
               "wall_s": time.perf_counter() - started, "planned": len(fixtures), "completed": len(results),
               "status_counts": {status: sum(r["status"] == status for r in results) for status in ["pass", "fail", "inconclusive", "error", "invalid"]},
               "sampled_memory_limit_pass": memory_ok, "telemetry": monitoring, "results": results,
               "scope": "Long-context final-answer quality, separate from forced-output capacity. Concurrent launch does not itself prove simultaneous KV residency. Memory sampling is not an allocation hard cap."}
    dump(out / "summary.json", summary)
    print(json.dumps(summary, indent=2))
    return 0 if summary["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
