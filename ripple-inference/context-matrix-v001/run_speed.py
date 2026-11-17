"""Bounded output-speed/long-natural-reasoning measurement on existing servers.

Frozen bench-v2 supplies transport and NVML telemetry. No server lifecycle changes.
Natural correctness gates speed eligibility. --force-length is diagnostic only.
"""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent / "bench-v2"
sys.path.insert(0, str(BENCH))
from ripple_bench import Client, dump, get_tokenizer
from telemetry import Telemetry
from workloads import add_context, builtin_code, builtin_general, local_count
from stream_speed import aggregate, analyze_stream


def check_answer(task, response, directory, oracle, forced):
    metrics = response["metrics"]
    content = response["message"].get("content") or ""
    if metrics.get("error") or not metrics.get("saw_done"):
        return {"status": "error", "pass": False, "reason": "Transport/server error"}
    if forced:
        return {"status": "forced_diagnostic", "pass": False, "reason": "Forced continuation is not a natural task correctness pass"}
    if metrics.get("finish_reason") == "length":
        return {"status": "inconclusive", "pass": False, "reason": "Natural output exhausted its cap"}
    if metrics.get("finish_reason") != "stop":
        return {"status": "error", "pass": False, "reason": "Unexpected finish reason"}
    if task["checker"] == "exact":
        correct = content.strip() == task["expected"]
        return {"status": "pass" if correct else "fail", "pass": correct}
    if task["checker"] == "external":
        answer = directory / "final-answer.txt"
        answer.write_text(content, encoding="utf-8")
        result = subprocess.run([sys.executable, str(Path(oracle).resolve()), "check", task["id"],
                                 "--answer-file", str(answer.resolve()), "--finish-reason", "stop"],
                                capture_output=True, text=True, timeout=45)
        try:
            checked = json.loads(result.stdout)
        except ValueError:
            return {"status": "checker_error", "pass": False, "stdout": result.stdout[:4000], "stderr": result.stderr[:4000]}
        correct = bool(checked.get("pass", checked.get("ok", False))) and result.returncode == 0
        return {"status": "pass" if correct else checked.get("status", "fail"), "pass": correct, "oracle": checked}
    if task["checker"] != "python_tests":
        raise ValueError("Unsupported checker")
    source = content.strip()
    if source.startswith("```python\n") and source.endswith("```"):
        source = source[len("```python\n"):-3].strip()
    code = directory / "generated_module.py"
    code.write_text(source, encoding="utf-8")
    checks = []
    for task_case in task["test_tasks"]:
        spec = directory / (task_case["function"] + "-tests.json")
        dump(spec, {key: task_case[key] for key in ("function", "cases", "forbid_mutation")})
        worker = subprocess.run([sys.executable, "-I", "-S", str(BENCH / "tool_worker.py"), str(spec.resolve()), str(code.resolve())],
                                capture_output=True, text=True, timeout=10)
        try:
            result = json.loads(worker.stdout)
        except ValueError:
            result = {"pass": False, "error": worker.stderr[:1000]}
        checks.append({"function": task_case["function"], "result": result})
    correct = all(check["result"]["pass"] for check in checks)
    return {"status": "pass" if correct else "fail", "pass": correct, "tests": checks}


def prepare(args, tokenizer):
    reasoning = []
    if "reasoning" in args.categories:
        loaded = json.loads(Path(args.reasoning_tasks).read_text(encoding="utf-8"))
        reasoning = loaded["tasks"] if isinstance(loaded, dict) else loaded
        reasoning = [{**task, "category": "reasoning", "checker": "external"} for task in reasoning]
    code = builtin_code(args.code_tasks) if "coding" in args.categories else None
    groups = []
    for repeat in range(args.repeats):
        for context in args.contexts:
            for concurrency in args.concurrencies:
                definitions = []
                for category in args.categories:
                    definitions += reasoning if category == "reasoning" else ([code] if category == "coding" else [{"id": "catalog_normalization_96", "category": "general"}])
                for definition in definitions:
                    if len(groups) >= args.max_cases:
                        return groups
                    group = {"id": f"{definition['id']}-{context}-c{concurrency}-r{repeat}", "category": definition["category"],
                             "context": context, "concurrency": concurrency, "repeat": repeat, "requests": []}
                    for lane in range(concurrency):
                        seed_key = f"{definition['id']}:{context}:{repeat}:{lane}:20261116"
                        seed = int(hashlib.sha256(seed_key.encode()).hexdigest()[:12], 16)
                        task = builtin_general(seed) if definition["category"] == "general" else definition
                        cap = args.max_output_tokens or task.get("max_tokens", 16384)
                        messages, prompt_tokens = add_context(tokenizer, task["messages"], context, cap, seed)
                        group["requests"].append({"task": task, "messages": messages, "max_tokens": cap,
                                                   "local_prompt_tokens": prompt_tokens, "seed": seed})
                    groups.append(group)
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["vllm", "sglang"], default="vllm")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--model", default="ripple")
    parser.add_argument("--api-key-env")
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--categories", default="reasoning")
    parser.add_argument("--contexts", default="short")
    parser.add_argument("--concurrencies", default="1")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--max-cases", type=int, default=3, help="Bounded category/context/concurrency/repeat groups")
    parser.add_argument("--max-output-tokens", type=int)
    parser.add_argument("--window-tokens", type=int, default=512)
    parser.add_argument("--min-reasoning-tokens", type=int, default=1024)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--force-length", action="store_true", help="Diagnostic only: min_tokens=cap + ignore_eos; not a natural-quality pass")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--prepared", help="Reuse exact prepared-cases.json from a prior CPU preparation")
    parser.add_argument("--reasoning-tasks", default=str(HERE.parent / "reasoning-cases/tasks.json"))
    parser.add_argument("--reasoning-oracle", default=str(HERE / "oracle.py"))
    parser.add_argument("--code-tasks", default=str(HERE.parent / "bench-expanded/tasks.json"))
    parser.add_argument("--server-manifest")
    parser.add_argument("--cache-label", default="unspecified-no-cache-reset")
    parser.add_argument("--gpu-index", type=int, default=0)
    parser.add_argument("--memory-limit-bytes", type=int, default=70000000000)
    args = parser.parse_args()
    args.categories = args.categories.split(",")
    args.contexts = args.contexts.split(",")
    args.concurrencies = [int(x) for x in args.concurrencies.split(",")]
    if not set(args.categories) <= {"general", "reasoning", "coding"} or not set(args.contexts) <= {"4k", "32k", "64k", "114k"} or not set(args.concurrencies) <= {1, 2}:
        parser.error("Unsupported category, context, or concurrency")
    if min(args.repeats, args.max_cases, args.window_tokens, args.timeout, args.min_reasoning_tokens) < 1 or (args.max_output_tokens is not None and args.max_output_tokens < 1):
        parser.error("Counts/caps must be positive")
    if not args.prepared or args.force_length:
        parser.error("Meaningful context matrix requires prepared inputs and natural output")
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        parser.error("Use a fresh empty output directory")
    out.mkdir(parents=True, exist_ok=True)
    tokenizer = get_tokenizer(args.tokenizer)
    if args.prepared:
        groups = [group for group in json.loads(Path(args.prepared).read_text(encoding="utf-8"))
                  if group["category"] in args.categories and group["context"] in args.contexts and group["concurrency"] in args.concurrencies][:args.max_cases]
    else:
        groups = prepare(args, tokenizer)
    if not groups:
        raise ValueError("No groups selected")
    for group in groups:
        for request in group["requests"]:
            count = local_count(tokenizer, request["messages"])
            if count != request["local_prompt_tokens"] or count + request["max_tokens"] > 131072:
                raise ValueError("Prepared fixture/tokenizer/window mismatch")
    sources = list(BENCH.glob("*.py")) + list(HERE.glob("*.py"))
    sources += [Path(path) for path in [args.reasoning_tasks, args.reasoning_oracle, args.code_tasks, args.prepared, args.server_manifest] if path and Path(path).is_file()]
    sources += [path for name in ["tokenizer.json", "tokenizer_config.json", "chat_template.jinja"] if (path := Path(args.tokenizer) / name).is_file()]
    dump(out / "manifest.json", {"args": vars(args), "started_unix": time.time(), "python": sys.version,
                                 "input_sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources},
                                 "objective": "Output tokens/second; reasoning category ranks reasoning-interior TPS. Memory/correctness are gates.",
                                 "context_definition": "4k/32k/64k/114k are actual prompt targets4096/32768/65536/114688 with4096 output reserve; independent meaningful context tasks."})
    dump(out / "prepared-cases.json", groups)
    if args.prepare_only:
        print(json.dumps({"prepared_groups": len(groups), "requests": sum(len(group["requests"]) for group in groups)}, indent=2))
        return 0
    client = Client(args.base_url, args.model, args.api_key_env, args.timeout, tokenizer, engine=args.engine)
    results = []
    with Telemetry(client, out / "telemetry.jsonl", gpu_index=args.gpu_index) as telemetry:
        for group in groups:
            barrier = threading.Barrier(len(group["requests"]))
            def run_one(item):
                lane, request = item
                directory = out / group["id"] / ("request_" + str(lane))
                extra = {"stream_options": {"include_usage": True, "continuous_usage_stats": True},
                         "chat_template_kwargs": {"clear_thinking": False}}
                if args.force_length:
                    extra.update(ignore_eos=True, min_tokens=request["max_tokens"])
                response = client.chat(request["messages"], directory, max_tokens=request["max_tokens"], temperature=0, extra=extra, barrier=barrier)
                metric = response["metrics"]
                usage = metric.get("usage") or {}
                speed = analyze_stream(directory / "stream.jsonl", metric.get("completion_tokens"), args.window_tokens)
                quality = check_answer(request["task"], response, directory, args.reasoning_oracle, args.force_length)
                prompt, completion = usage.get("prompt_tokens"), usage.get("completion_tokens")
                window_ok = type(prompt) is int and type(completion) is int and prompt + request["max_tokens"] <= 131072 and 0 <= completion <= request["max_tokens"]
                phase = "reasoning_inner" if group["category"] == "reasoning" else "post_first_burst"
                enough_reasoning = group["category"] != "reasoning" or speed["reasoning_inner"]["observed_tokens"] >= args.min_reasoning_tokens
                eligible = quality["pass"] and window_ok and speed[phase]["fixed_window_complete"] and enough_reasoning and not speed["counter_errors"]
                result = {"lane": lane, "task_id": request["task"]["id"], "category": group["category"], "quality": quality,
                          "speed": speed, "primary_speed_phase": phase, "speed_eligible_before_memory_gate": eligible,
                          "primary_phase_tps": speed[phase].get("tokens_per_second"),
                          "primary_fixed_window_tps": speed[phase].get("fixed_window_tps"),
                          "actual_token_window_pass": window_ok, "local_prompt_tokens": request["local_prompt_tokens"],
                          "server_prompt_matches_local": prompt == request["local_prompt_tokens"],
                          "server_reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                          "reasoning_character_count": len(response["message"].get("reasoning_content") or ""),
                          "truncated": metric.get("finish_reason") == "length", "metrics": metric,
                          "forced_length_completed": completion == request["max_tokens"] if args.force_length else None,
                          "response_wall_output_tps": completion / metric["response_s"] if type(completion) is int and metric["response_s"] > 0 else None,
                          "speculation_note": "Speculative metrics are whole-request; no phase acceptance attribution is made."}
                dump(directory / "speed-result.json", result)
                return result
            with concurrent.futures.ThreadPoolExecutor(max_workers=len(group["requests"])) as pool:
                requests = list(pool.map(run_one, enumerate(group["requests"])))
            metrics = [request["metrics"] for request in requests]
            count = sum(metric["completion_tokens"] for metric in metrics) if all(type(metric.get("completion_tokens")) is int for metric in metrics) else None
            wall = max(metric["wall_finished_unix"] for metric in metrics) - min(metric["wall_started_unix"] for metric in metrics)
            result = {key: group[key] for key in ("id", "category", "context", "concurrency", "repeat")}
            result.update(requests=requests, forced_length=args.force_length,
                          aggregate_response_wall_output_tps=count / wall if count is not None and wall > 0 else None,
                          aggregate_post_first_burst=aggregate(requests, "post_first_burst"),
                          aggregate_reasoning_inner=aggregate(requests, "reasoning_inner"))
            results.append(result)
            dump(out / group["id"] / "summary.json", result)
            dump(out / "partial-results.json", results)
            peak = telemetry.summary()["sampled_peak_gpu_memory_bytes"]
            if any(metric.get("error") for metric in metrics) or (peak is not None and peak > args.memory_limit_bytes):
                break
        time.sleep(0.5)
    monitoring = telemetry.summary()
    peak = monitoring["sampled_peak_gpu_memory_bytes"]
    memory_ok = monitoring["primary_memory_evidence_complete"] and peak is not None and peak <= args.memory_limit_bytes
    for result in results:
        phase = "aggregate_reasoning_inner" if result["category"] == "reasoning" else "aggregate_post_first_burst"
        overlap = result[phase].get("all_request_phase_overlap_s")
        result["primary_aggregate_phase_tps"] = result[phase].get("aggregate_active_interval_tps")
        result["speed_ranking_eligible"] = memory_ok and all(request["speed_eligible_before_memory_gate"] for request in result["requests"]) and (result["concurrency"] == 1 or (overlap is not None and overlap > 0))
    summary = {"engine": args.engine, "forced_length": args.force_length, "planned_groups": len(groups), "completed_groups": len(results),
               "all_groups_speed_eligible": len(results) == len(groups) and all(result["speed_ranking_eligible"] for result in results),
               "memory_gate_pass": memory_ok, "telemetry": monitoring, "groups": results,
               "scope": "Client-observed cumulative-token speed. Natural correctness and complete memory evidence gate ranking. Forced-length runs are diagnostic. No server configuration changes or automatic engine selection."}
    dump(out / "summary.json", summary)
    print(json.dumps(summary, indent=2))
    return 0 if summary["all_groups_speed_eligible"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
