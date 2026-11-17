"""Feature-only runtime gate for the byte-identical frozen v002 Ripple parser.

The primary agent owns launches and the memory supervisor. This client never
starts/stops a server. --prepare-only performs no network or GPU operations.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit

PLUGIN_SHA256 = "de648a550ca17f099b2cd23845c5b37a70ddade11b0babfaa9eabbfc8d165ec7"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def strict_object(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    value = json.loads(text or "", object_pairs_hook=pairs,
                       parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    if type(value) is not dict:
        raise ValueError("Final JSON root must be an object")
    return value


def exact_answer(value, expected):
    return (set(value) == set(expected) and
            all(type(value[k]) is type(answer) and value[k] == answer
                for k, answer in expected.items()))


def build_case(task, constrained, engine):
    messages = copy.deepcopy(task["messages"])
    messages.append({"role": "assistant", "content": "<think>\n"})
    extra = {"continue_final_message": True, "add_generation_prompt": False,
             "chat_template_kwargs": {"clear_thinking": False, "thinking": True},
             "seed": 42,
             "stream_options": {"include_usage": True, "continuous_usage_stats": True}}
    if engine == "vllm":
        extra["include_reasoning"] = True
    else:
        extra.update(separate_reasoning=True, stream_reasoning=True)
    if constrained:
        extra["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "ripple_prefill_runtime_gate", "strict": True,
            "schema": copy.deepcopy(task["schema"])}}
    return {"id": task["id"] + ("__schema" if constrained else "__unconstrained"),
            "constrained": constrained, "messages": messages, "extra": extra,
            "max_tokens": task["max_tokens"], "context_tokens": task["context_tokens"]}


def count_case(tokenizer, case, count_function):
    class Renderer:
        def apply_chat_template(self, messages, **ignored):
            return tokenizer.apply_chat_template(messages, tokenize=True,
                add_generation_prompt=False, continue_final_message=True,
                **case["extra"]["chat_template_kwargs"])
    return count_function(Renderer(), case["messages"])


def assess(case, task, response, oracle, min_reasoning_tokens):
    metrics, message = response["metrics"], response["message"]
    usage = metrics.get("usage") or {}
    prompt, completion = usage.get("prompt_tokens"), usage.get("completion_tokens")
    spec = metrics.get("speculative_decoding") or {}
    counts = {key: spec.get(key) for key in (
        "num_spec_steps", "num_draft_tokens", "num_verified_draft_tokens", "num_accepted_draft_tokens")}
    rounds, proposed, verified, accepted = counts.values()
    if metrics.get("engine") == "sglang":
        # The nominal proposal count is deliberately not relabeled verified.
        nominal = spec.get("num_draft_tokens_nominal")
        valid_counts = all(type(x) is int and x >= 0 for x in (rounds, nominal, accepted))
        active = valid_counts and rounds > 0 and nominal > 0
    else:
        valid_counts = (all(type(x) is int and x >= 0 for x in counts.values())
                        and proposed >= verified >= accepted)
        active = valid_counts and rounds > 0 and proposed > 0 and verified > 0
    reasoning = message.get("reasoning_content") or message.get("reasoning") or ""
    try:
        value = strict_object(message.get("content"))
        if task.get("oracle_task"):
            evaluation = oracle.check(task["oracle_task"], json.dumps(value), metrics.get("finish_reason"))
            final_ok = evaluation["pass"]
        else:
            final_ok = exact_answer(value, task["expected"])
            evaluation = {"pass": final_ok, "expected": task["expected"], "answer": value}
    except (TypeError, ValueError, KeyError) as exc:
        final_ok, evaluation = False, {"pass": False, "error": str(exc)}
    window = (type(prompt) is int and type(completion) is int and
              prompt == case["local_prompt_tokens"] and
              0 <= completion <= case["max_tokens"] and
              prompt + case["max_tokens"] <= case["context_tokens"])
    checks = {
        "normal_finish": not metrics.get("error") and metrics.get("saw_done") and metrics.get("finish_reason") == "stop",
        "strict_correct_final_json": final_ok,
        "streamed_reasoning": bool(reasoning.strip()) and metrics.get("first_reasoning_delta_s") is not None,
        "actual_prompt_and_reserved_window": window,
        "active_verified_speculation": bool(active),
    }
    # Retokenization is a text-length diagnostic, not a server usage count and
    # not a claim that accepted drafts belong specifically to reasoning.
    reasoning_tokens = metrics.get("retokenized_reasoning_tokens")
    enough_reasoning = type(reasoning_tokens) is int and reasoning_tokens >= min_reasoning_tokens
    useful_drafts = type(accepted) is int and accepted > 0
    feature_pass = all(checks.values())
    long_pass = feature_pass and enough_reasoning and useful_drafts
    if metrics.get("error"):
        status = "error"
    elif metrics.get("finish_reason") == "length":
        status = "inconclusive_output_cap"
    elif not feature_pass:
        status = "fail" if valid_counts and type(prompt) is int else "inconclusive_evidence"
    elif min_reasoning_tokens > 1 and not long_pass:
        status = "inconclusive_long_reasoning"
    else:
        status = "pass"
    return {"id": case["id"], "status": status, "pass": status == "pass",
            "feature_pass": feature_pass, "checks": checks, "oracle": evaluation,
            "minimum_retokenized_reasoning_tokens": min_reasoning_tokens,
            "retokenized_reasoning_tokens": reasoning_tokens,
            "long_reasoning_observed": enough_reasoning,
            "positive_accepted_drafts": useful_drafts,
            "server_reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "speculation_whole_request": spec, "metrics": metrics,
            "scope": "Feature gate. Whole-request speculative counts cannot locate acceptance in reasoning/final phases or prove acceleration. Retokenized reasoning length is not additive to server usage."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--stage", choices=["quick", "natural", "long"], required=True)
    parser.add_argument("--engine", choices=["vllm", "sglang"], default="vllm")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--model", default="ripple")
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("--api-key-env", default="VLLM_API_KEY")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--task-id", choices=["reasoning_v2_schedule_6jobs", "reasoning_v2_assignment_6x6"], default="reasoning_v2_schedule_6jobs")
    parser.add_argument("--fixture-file", type=Path)
    parser.add_argument("--fixture-id", default="tuning_checksum")
    parser.add_argument("--schema-only", action="store_true")
    parser.add_argument("--min-reasoning-tokens", type=int, default=512)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    if args.timeout < 1 or args.min_reasoning_tokens < 1:
        parser.error("Timeout and reasoning length must be positive")
    parsed_url = urlsplit(args.base_url)
    if (parsed_url.scheme != "http" or parsed_url.hostname not in ("127.0.0.1", "localhost", "::1")
            or parsed_url.username or parsed_url.password):
        parser.error("Use the existing loopback HTTP endpoint; do not put credentials in the URL")
    if args.output.exists() and any(args.output.iterdir()):
        parser.error("Use a fresh empty output directory")
    args.output.mkdir(parents=True, exist_ok=True)
    root = args.repo_root.resolve()
    sys.path.insert(0, str(root / "bench-v2"))
    from ripple_bench import Client, dump, get_tokenizer, smoke
    from long_context import template_token_count
    from telemetry import Telemetry
    oracle = load_module("runtime_gate_oracle", root / "reasoning-cases-v2" / "oracle.py")
    tokenizer = get_tokenizer(args.tokenizer)
    plugin = Path(__file__).with_name("ripple_prefill_reasoning.py")
    if hashlib.sha256(plugin.read_bytes()).hexdigest() != PLUGIN_SHA256:
        raise ValueError("Candidate plugin must remain byte-identical to frozen v002")
    sources = list((root / "bench-v2").glob("*.py")) + [Path(__file__), plugin,
        root / "reasoning-cases-v2" / "oracle.py", root / "reasoning-cases-v2" / "tasks.json"]
    if args.stage == "quick":
        task = {"id": "arithmetic_317_23_89_7", "messages": [{"role": "user", "content":
            "Compute 317 * 23 - 89 * 7. Return the final answer only as a JSON object with one integer field named answer."}],
            "schema": {"type": "object", "properties": {"answer": {"type": "integer"}},
                       "required": ["answer"], "additionalProperties": False},
            "expected": {"answer": 6668}, "max_tokens": 2048, "context_tokens": 131072}
    elif args.stage == "natural":
        tasks = json.loads((root / "reasoning-cases-v2" / "tasks.json").read_text(encoding="utf-8"))["tasks"]
        original = next(task for task in tasks if task["id"] == args.task_id)
        task = {"id": original["id"], "messages": copy.deepcopy(original["messages"]),
                "schema": original["answer_schema"], "max_tokens": original["max_tokens"],
                "context_tokens": 131072, "oracle_task": original}
    else:
        if args.fixture_file:
            sources.append(args.fixture_file)
            tasks = json.loads(args.fixture_file.read_text(encoding="utf-8"))
            matches = [task for task in tasks if task["id"] == args.fixture_id and task.get("kind") == "checksum"]
            if len(matches) != 1:
                raise ValueError("Require exactly one original checksum fixture")
            task = matches[0]
        else:
            source = root / "long-quality-v2" / "quality_fixtures.py"
            sources.append(source)
            fixtures = load_module("runtime_gate_quality_fixtures", source)
            definition = next(d for d in fixtures.DEFINITIONS if d["id"] == args.fixture_id and d["kind"] == "checksum")
            task = fixtures.make_fixture(tokenizer, definition, context_tokens=131072, max_tokens=8192, margin_tokens=128)
    if task["context_tokens"] != 131072:
        raise ValueError("This gate is pinned to the131072-token deployment")
    cases = [build_case(task, True, args.engine)] if args.schema_only or args.stage == "quick" else [
        build_case(task, False, args.engine), build_case(task, True, args.engine)]
    for case in cases:
        case["local_prompt_tokens"] = count_case(tokenizer, case, template_token_count)
        if case["local_prompt_tokens"] + case["max_tokens"] > case["context_tokens"]:
            raise ValueError("Complete unchanged fixture plus assistant continuation exceeds the reserved token window")
    sources += [p for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja")
                if (p := Path(args.tokenizer) / name).is_file()]
    metadata = vars(args).copy()
    metadata = {key: str(value) if isinstance(value, Path) else value for key, value in metadata.items()}
    dump(args.output / "manifest.json", {"args": metadata, "started_unix": time.time(),
        "sources_sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources},
        "plugin_v002_sha256": PLUGIN_SHA256,
        "scope": "Feature gate only; no speed ranking or phase acceptance claim. Primary supervisor owns70e9-byte memory enforcement."})
    dump(args.output / "task.json", task)
    dump(args.output / "prepared-cases.json", cases)
    if args.prepare_only:
        print(json.dumps({"prepared": len(cases), "stage": args.stage, "output": str(args.output)}))
        return 0
    client = Client(args.base_url, args.model, args.api_key_env, args.timeout, tokenizer, engine=args.engine)
    results, native = [], None
    minimum = args.min_reasoning_tokens if args.stage == "natural" else 1
    with Telemetry(client, args.output / "telemetry.jsonl") as telemetry:
        if args.stage == "quick":
            native = smoke(client, args.output / "ordinary-smoke", 2048)
            native["per_request_speculation"] = []
            for name in ("plain", "schema", "schema_adversarial", "tool_turn_1", "tool_turn_2"):
                path = args.output / "ordinary-smoke" / name / "response.json"
                if not path.exists():
                    continue
                saved = json.loads(path.read_text(encoding="utf-8"))
                metrics = saved["metrics"]
                spec = metrics.get("speculative_decoding") or {}
                active = metrics.get("speculation_active") is True
                if args.engine == "vllm":
                    verified = spec.get("num_verified_draft_tokens")
                    active = active and type(verified) is int and verified > 0
                native["per_request_speculation"].append({"case": name,
                    "active_verification": active, "whole_request": spec})
                # Tiny two-token replies need not have accepted drafts. The
                # longer schema/tool cases must prove verification remained on.
                if name in ("schema", "schema_adversarial", "tool_turn_1") and not active:
                    native["pass"] = False
        if native is None or native["pass"]:
            for case in cases:
                response = client.chat(case["messages"], args.output / case["id"],
                    max_tokens=case["max_tokens"], temperature=0, extra=case["extra"])
                result = assess(case, task, response, oracle, minimum)
                dump(args.output / case["id"] / "feature-result.json", result)
                results.append(result)
                dump(args.output / "partial-results.json", results)
                if result["status"] == "error":
                    break
        time.sleep(0.5)
    passed = (native is None or native["pass"]) and len(results) == len(cases) and all(r["pass"] for r in results)
    summary = {"stage": args.stage, "pass": passed, "native_smoke": native, "results": results,
        "telemetry": telemetry.summary(),
        "scope": "Strict fixture-specific final JSON checks; schemas do not encode the correct answer. A short correct rationale can pass feature checks but leave the requested long-reasoning trial inconclusive. No acceptance-phase attribution or speculative speedup is inferred."}
    dump(args.output / "summary.json", summary)
    print(json.dumps({"stage": args.stage, "pass": passed,
        "statuses": [{"id": r["id"], "status": r["status"]} for r in results], "output": str(args.output)}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
