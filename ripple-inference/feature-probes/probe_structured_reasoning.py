"""Compare direct JSON with explicit thinking/continuation on an existing server.

Default arithmetic: 317*23 - 89*7 = 6668. The answer is evaluator-only; the
schema contains no answer enum/constant. --prepare-only never calls an endpoint.
Optional --fixture-file reuses an original long-quality checksum fixture without
changing its archive, schema, or answer, and recounts the continued payload.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bench-v2"))
from ripple_bench import Client, dump, get_tokenizer
from long_context import template_token_count
from engine_metrics import speculation_is_active
from telemetry import Telemetry


def short_task(max_tokens=2048):
    return {"id": "arithmetic_317_23_89_7", "messages": [{"role": "user", "content":
            "Compute 317 * 23 - 89 * 7. Return the final answer only as a JSON object with one integer field named answer."}],
            "schema": {"type": "object", "properties": {"answer": {"type": "integer"}},
                       "required": ["answer"], "additionalProperties": False},
            "expected": {"answer": 317 * 23 - 89 * 7}, "max_tokens": max_tokens, "context_tokens": 131072}


def build_case(task, mode, engine):
    messages = copy.deepcopy(task["messages"])
    extra = {"chat_template_kwargs": {"clear_thinking": False},
             "response_format": {"type": "json_schema", "json_schema": {
                 "name": "structured_reasoning_probe", "strict": True, "schema": copy.deepcopy(task["schema"])}}}
    if engine == "sglang":
        extra.update(separate_reasoning=True, stream_reasoning=True)
    else:
        # vLLM is an explicitly labeled diagnostic: the pinned Ripple parser
        # does not provide this request-only reasoning+schema path.
        extra["include_reasoning"] = True
    if mode == "thinking":
        messages.append({"role": "assistant", "content": "<think>\n"})
        extra["continue_final_message"] = True
        extra["chat_template_kwargs"]["thinking"] = True
    elif mode != "direct":
        raise ValueError("Mode must be direct or thinking")
    return {"mode": mode, "messages": messages, "extra": extra, "max_tokens": task["max_tokens"],
            "context_tokens": task["context_tokens"], "expected": copy.deepcopy(task["expected"])}


def count_case(tokenizer, case):
    continuation = case["extra"].get("continue_final_message", False)
    class Rendering:
        def apply_chat_template(self, messages, **ignored):
            return tokenizer.apply_chat_template(messages, tokenize=True,
                       add_generation_prompt=not continuation, continue_final_message=continuation,
                       **case["extra"]["chat_template_kwargs"])
    return template_token_count(Rendering(), case["messages"])


def final_matches(content, expected):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate key")
            result[key] = value
        return result
    try:
        value = json.loads(content or "", object_pairs_hook=unique_pairs)
    except (TypeError, ValueError):
        return False
    return (type(value) is dict and set(value) == set(expected)
            and all(type(value[key]) is type(answer) and value[key] == answer for key, answer in expected.items()))


def assess(case, response):
    metrics, message = response["metrics"], response["message"]
    usage = metrics.get("usage") or {}
    prompt, completion = usage.get("prompt_tokens"), usage.get("completion_tokens")
    window = (type(prompt) is int and type(completion) is int and prompt >= 0 and 0 <= completion <= case["max_tokens"]
              and prompt + case["max_tokens"] <= case["context_tokens"] and prompt + completion <= case["context_tokens"])
    reasoning = bool((message.get("reasoning_content") or message.get("reasoning") or "").strip())
    streamed_reasoning = reasoning and metrics.get("first_reasoning_delta_s") is not None
    spec = metrics.get("speculative_decoding")
    active = speculation_is_active(spec)
    checks = {"normal_finish": not metrics.get("error") and metrics.get("saw_done") and metrics.get("finish_reason") == "stop",
              "valid_correct_final_json": final_matches(message.get("content"), case["expected"]),
              "nonempty_streamed_reasoning": streamed_reasoning,
              "active_verification": active is True, "actual_reserved_token_window": window}
    required = ["normal_finish", "valid_correct_final_json", "active_verification", "actual_reserved_token_window"]
    if case["mode"] == "thinking":
        required.append("nonempty_streamed_reasoning")
    if metrics.get("error"):
        status = "error"
    elif metrics.get("finish_reason") == "length":
        status = "inconclusive"
    elif not usage or active is None:
        status = "inconclusive"
    else:
        status = "pass" if all(checks[key] for key in required) else "fail"
    return {"mode": case["mode"], "status": status, "pass": status == "pass", "checks": checks,
            "local_prompt_tokens": case["local_prompt_tokens"], "server_prompt_tokens": prompt,
            "server_prompt_matches_local": prompt == case["local_prompt_tokens"],
            "server_completion_tokens": completion,
            "server_reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "reasoning_characters": len(message.get("reasoning_content") or message.get("reasoning") or ""),
            "metrics": metrics,
            "note": "Counters cover the whole request, not separate reasoning/final phases. Positive verification does not establish speedup."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["sglang", "vllm"], default="sglang")
    parser.add_argument("--base-url", default="http://127.0.0.1:8001")
    parser.add_argument("--model", default="ripple")
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--api-key-env")
    parser.add_argument("--max-tokens", type=int, default=2048, help="Short task cap; prepared long fixture keeps its own cap")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--case", choices=["both", "direct", "thinking"], default="both")
    parser.add_argument("--fixture-file", help="Original prepared long-quality fixtures.json")
    parser.add_argument("--fixture-id", default="tuning_checksum")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--gpu-index", type=int, default=0)
    args = parser.parse_args()
    if args.max_tokens < 1 or args.timeout < 1:
        parser.error("Output cap and timeout must be positive")
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        parser.error("Use a fresh empty output directory")
    out.mkdir(parents=True, exist_ok=True)
    task = short_task(args.max_tokens)
    if args.fixture_file:
        fixtures = json.loads(Path(args.fixture_file).read_text(encoding="utf-8"))
        matches = [fixture for fixture in fixtures if fixture["id"] == args.fixture_id]
        if len(matches) != 1 or matches[0].get("kind") != "checksum":
            raise ValueError("Select exactly one original checksum fixture")
        task = matches[0]
    if task["context_tokens"] > 131072:
        raise ValueError("Context window must not exceed 131072")
    tokenizer = get_tokenizer(args.tokenizer)
    modes = ["direct", "thinking"] if args.case == "both" else [args.case]
    cases = [build_case(task, mode, args.engine) for mode in modes]
    for case in cases:
        case["local_prompt_tokens"] = count_case(tokenizer, case)
        if case["local_prompt_tokens"] + case["max_tokens"] > case["context_tokens"]:
            raise ValueError("Assistant continuation plus output reserve exceeds total context; original fixture was not truncated")
    paths = sorted((HERE.parent / "bench-v2").glob("*.py")) + [Path(__file__).resolve()]
    paths += [path for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja", "special_tokens_map.json")
              if (path := Path(args.tokenizer) / name).is_file()]
    if args.fixture_file:
        paths.append(Path(args.fixture_file))
    manifest = {"args": vars(args), "started_unix": time.time(), "task_id": task["id"],
                "source_sha256": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                "case_budgets": [{key: case[key] for key in ("mode", "local_prompt_tokens", "max_tokens", "context_tokens")} for case in cases],
                "scope": "Feature probe, serial direct/thinking comparison. Pinned SGLang continuation path; vLLM is a diagnostic of its documented parser limitation."}
    dump(out / "manifest.json", manifest)
    dump(out / "prepared-cases.json", cases)
    if args.prepare_only:
        print(json.dumps(manifest, indent=2))
        return 0
    client = Client(args.base_url, args.model, args.api_key_env, args.timeout, tokenizer, engine=args.engine)
    results = []
    with Telemetry(client, out / "telemetry.jsonl", gpu_index=args.gpu_index) as telemetry:
        for case in cases:
            response = client.chat(case["messages"], out / case["mode"], max_tokens=case["max_tokens"], temperature=0, extra=case["extra"])
            result = assess(case, response)
            dump(out / case["mode"] / "feature-result.json", result)
            results.append(result)
        time.sleep(0.5)
    summary = {"engine": args.engine, "task_id": task["id"], "pass": all(r["pass"] for r in results),
               "results": results, "telemetry": telemetry.summary(),
               "scope": "Feature-only pass; primary supervisor owns memory guard. A direct case does not require reasoning. Thinking case requires nonempty generated reasoning, exact final JSON, normal finish, valid usage window, and active per-request verification."}
    dump(out / "summary.json", summary)
    print(json.dumps(summary, indent=2))
    return 0 if summary["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
