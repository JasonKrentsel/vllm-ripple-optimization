#!/usr/bin/env python3
"""Probe Ripple prompt retention through tokenize endpoints; never generate tokens.

API secrets come only from the named environment variable. The local tokenizer.json
is loaded with the tokenizers library, without HF remote code or model weights.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib import error, parse, request

PROBE_VERSION = 1
ASSISTANT_BLOCK = re.compile(r"<\|im_start\|>assistant\n(.*?)<\|im_end\|>", re.S)
ALIASES = ("compat_both", "reasoning_content_only", "reasoning_only")


def digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def canonical_bytes(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def redact(value, secret: str):
    if isinstance(value, str):
        return value.replace(secret, "[REDACTED]") if secret else value
    if isinstance(value, dict):
        return {str(k): redact(v, secret) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, secret) for v in value]
    return value


def save_json(path: Path, value, secret=""):
    path.write_text(json.dumps(redact(value, secret), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fixture(name: str, model: str, alias: str, clear: bool, strict_tools=False):
    sentinel = "RIPPLE_HISTORY_PROBE__" + name.upper() + "_01"
    assistant = {"role": "assistant", "content": "Visible prior answer." if name == "ordinary" else None}
    if alias in ("compat_both", "reasoning_content_only"):
        assistant["reasoning_content"] = sentinel
    if alias in ("compat_both", "reasoning_only"):
        assistant["reasoning"] = sentinel
    messages = [{"role": "system", "content": "Synthetic prompt-rendering probe."},
                {"role": "user", "content": "Look up the example and then continue."}, assistant]
    payload = {"model": model, "messages": messages,
               "chat_template_kwargs": {"clear_thinking": clear},
               "add_generation_prompt": True, "continue_final_message": False,
               "add_special_tokens": False}
    if name == "tool":
        assistant["tool_calls"] = [{"id": "call_probe_1", "type": "function", "function": {
            "name": "probe_lookup", "arguments": '{"key":"example"}'}}]
        messages.append({"role": "tool", "tool_call_id": "call_probe_1", "content": '{"result":"found"}'})
        payload["tools"] = [{"type": "function", "function": {
            "name": "probe_lookup", "description": "Look up a synthetic key.",
            "parameters": {"type": "object", "properties": {"key": {"type": "string"}},
                           "required": ["key"], "additionalProperties": False},
            "strict": strict_tools}}]
    else:
        messages.append({"role": "user", "content": "Continue from the previous answer."})
    return payload, sentinel


def inspect_prompt(prompt: str, sentinel: str, clear: bool, fixture_name: str):
    blocks = ASSISTANT_BLOCK.findall(prompt)
    block = blocks[0] if len(blocks) == 1 else ""
    framed = "<think>\n" + sentinel + "\n</think>\n"
    checks = {
        "exactly_one_closed_historical_assistant": len(blocks) == 1,
        "generation_prompt_present": prompt.endswith("<|im_start|>assistant\n"),
        "sentinel_count_correct": prompt.count(sentinel) == (0 if clear else 1),
        "thinking_frame_correct": ("<think>" not in block and "</think>" not in block) if clear else block.startswith(framed),
        "sentinel_inside_history": sentinel not in prompt if clear else sentinel in block,
    }
    diagnostics = {}
    if fixture_name == "ordinary":
        checks["visible_prior_answer_retained"] = "Visible prior answer." in block
    else:
        match = re.search(r"<tool_call>\n(.*?)\n</tool_call>", block, re.S)
        try:
            call = json.loads(match.group(1)) if match else None
        except (ValueError, TypeError):
            call = None
        checks["tool_call_retained_as_object"] = (
            isinstance(call, dict) and call.get("name") == "probe_lookup"
            and call.get("arguments") == {"key": "example"})
        checks["tool_result_retained"] = '<tool_response>\n{"result":"found"}\n</tool_response>' in prompt
        diagnostics["rendered_tool_arguments_are_object"] = bool(checks["tool_call_retained_as_object"])
    return {"pass": all(checks.values()), "checks": checks, "diagnostics": diagnostics,
            "sentinel_count": prompt.count(sentinel), "assistant_block_count": len(blocks),
            "framed_sentinel_count": prompt.count(framed), "clear_thinking": clear}


def flatten_token_ids(body):
    tokens = body.get("tokens")
    if isinstance(tokens, list) and len(tokens) == 1 and isinstance(tokens[0], list):
        tokens = tokens[0]
    if not isinstance(tokens, list) or not tokens or any(type(x) is not int or x < 0 for x in tokens):
        raise ValueError("Tokenize response has no nonempty integer tokens array")
    count = body.get("count")
    if isinstance(count, list) and len(count) == 1:
        count = count[0]
    if count is not None and count != len(tokens):
        raise ValueError("Tokenize response count disagrees with tokens length")
    return tokens


class TokenizeClient:
    def __init__(self, base_url, api_key, timeout, path=None):
        parsed = parse.urlsplit(base_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Base URL must be HTTP(S), without credentials, query, or fragment")
        base_path = parsed.path.rstrip("/")
        if base_path.endswith("/v1"):
            base_path = base_path[:-3]
        self.base_url = parse.urlunsplit((parsed.scheme, parsed.netloc, base_path, "", ""))
        if path and (not path.startswith("/") or "?" in path or "#" in path):
            raise ValueError("Tokenize path must be an absolute API path without query/fragment")
        self.paths = [path] if path else ["/tokenize", "/v1/tokenize"]
        self.selected_path = None
        self.api_key = api_key
        self.timeout = timeout

    def post(self, payload):
        paths = [self.selected_path] if self.selected_path else self.paths
        last_error = None
        for path in paths:
            req = request.Request(self.base_url + path, data=canonical_bytes(payload), method="POST",
                                  headers={"Authorization": "Bearer " + self.api_key,
                                           "Content-Type": "application/json"})
            started = time.perf_counter()
            try:
                with request.urlopen(req, timeout=self.timeout) as response:
                    raw = response.read()
                    status = response.status
                self.selected_path = path
                return json.loads(raw), {"http_status": status, "path": path,
                                         "elapsed_s": time.perf_counter() - started}
            except error.HTTPError as exc:
                detail = exc.read(4096).decode("utf-8", "replace")
                last_error = RuntimeError(f"Tokenize HTTP {exc.code} at {path}: {detail}")
                if exc.code not in (404, 405) or self.selected_path:
                    raise last_error from None
        raise last_error or RuntimeError("No tokenize endpoint available")


def run_probe(args):
    key = os.environ.get(args.api_key_env)
    if not key:
        raise RuntimeError(f"Required API-key environment variable is empty: {args.api_key_env}")
    tokenizer_file = args.tokenizer / "tokenizer.json" if args.tokenizer.is_dir() else args.tokenizer
    from tokenizers import Tokenizer
    tokenizer = Tokenizer.from_file(str(tokenizer_file))
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    if (output / "report.json").exists():
        raise FileExistsError("Output already contains report.json; use a fresh run directory")
    client = TokenizeClient(args.base_url, key, args.timeout, args.tokenize_path)
    report = {
        "probe_version": PROBE_VERSION, "label": args.label, "scope": "tokenize_rendering_only",
        "generation_requests_sent": 0, "started_unix": time.time(), "base_url": client.base_url,
        "model": args.model, "tokenizer_sha256": digest_bytes(tokenizer_file.read_bytes()),
        "tokenizers_version": importlib.metadata.version("tokenizers"),
        "script_sha256": digest_bytes(Path(__file__).read_bytes()), "strict_tools_requested": args.strict_tools,
        "warning": "vLLM tokenize bypasses ChatCompletionRequest's legacy reasoning alias normalizer; alias diagnostics are not chat-retention verdicts.",
        "cases": [],
    }
    if args.template:
        report["supplied_template_sha256"] = digest_bytes(args.template.read_bytes())
        report["template_hash_is_server_verified"] = False
    for alias in ALIASES:
        for name in ("ordinary", "tool"):
            for clear in (False, True):
                case_id = f"{alias}__{name}__{'clear' if clear else 'retain'}"
                payload, sentinel = fixture(name, args.model, alias, clear, args.strict_tools)
                comparable_payload = copy.deepcopy(payload)
                comparable_payload.pop("model", None)
                record = {"id": case_id, "alias": alias, "fixture": name, "clear_thinking": clear,
                          "comparable_request_sha256": digest_bytes(canonical_bytes(comparable_payload))}
                save_json(output / f"{case_id}.request.json", payload, key)
                try:
                    body, transport = client.post(payload)
                    save_json(output / f"{case_id}.response.json", body, key)
                    tokens = flatten_token_ids(body)
                    prompt = tokenizer.decode(tokens, skip_special_tokens=False)
                    record.update(transport)
                    record.update(inspect_prompt(prompt, sentinel, clear, name))
                    record.update({"token_count": len(tokens), "prompt_sha256": digest_bytes(prompt.encode()),
                                   "token_ids_sha256": digest_bytes(canonical_bytes(tokens))})
                    (output / f"{case_id}.prompt.txt").write_text(redact(prompt, key), encoding="utf-8")
                except Exception as exc:
                    record.update({"pass": False, "error": redact(str(exc), key)})
                report["cases"].append(record)
                save_json(output / "progress.json", report, key)
    primary = [x for x in report["cases"] if x["alias"] == "compat_both"]
    report["final_pass"] = len(primary) == 4 and all(x["pass"] for x in primary)
    report["final_pass_meaning"] = "Both-alias tokenize payload preserves one framed reasoning block and removes it under clear_thinking, for ordinary and tool histories. Does not independently prove chat-completion normalization."
    report["selected_path"] = client.selected_path
    report["finished_unix"] = time.time()
    report["alias_diagnostic_pass_counts"] = {a: sum(x["pass"] for x in report["cases"] if x["alias"] == a) for a in ALIASES}
    save_json(output / "report.json", report, key)
    print(json.dumps({"final_pass": report["final_pass"], "report": str(output / "report.json"),
                      "alias_diagnostic_pass_counts": report["alias_diagnostic_pass_counts"]}))
    return 0 if report["final_pass"] else 1


def compare_reports(args):
    left, right = [json.loads(p.read_text(encoding="utf-8")) for p in args.compare]
    lm = {x["id"]: x for x in left["cases"] if x["alias"] == "compat_both"}
    rm = {x["id"]: x for x in right["cases"] if x["alias"] == "compat_both"}
    cases = {}
    for key in sorted(set(lm) | set(rm)):
        a, b = lm.get(key, {}), rm.get(key, {})
        cases[key] = {"both_passed": a.get("pass", False) and b.get("pass", False),
                      "same_comparable_request": bool(a.get("comparable_request_sha256")) and a.get("comparable_request_sha256") == b.get("comparable_request_sha256"),
                      "same_prompt": bool(a.get("prompt_sha256")) and a.get("prompt_sha256") == b.get("prompt_sha256"),
                      "same_token_ids": bool(a.get("token_ids_sha256")) and a.get("token_ids_sha256") == b.get("token_ids_sha256")}
    report = {"probe_version": PROBE_VERSION, "scope": "cross_engine_tokenize_parity",
              "inputs": [str(p) for p in args.compare], "labels": [left.get("label"), right.get("label")],
              "both_retention_probes_passed": left.get("final_pass", False) and right.get("final_pass", False),
              "same_tokenizer": left.get("tokenizer_sha256") == right.get("tokenizer_sha256"), "cases": cases}
    report["final_pass"] = (report["both_retention_probes_passed"] and report["same_tokenizer"]
                            and len(cases) == 4 and all(all(v.values()) for v in cases.values()))
    args.output.mkdir(parents=True, exist_ok=True)
    path = args.output / "comparison.json"
    if path.exists():
        raise FileExistsError("Comparison already exists; use a fresh output directory")
    save_json(path, report)
    print(json.dumps({"final_pass": report["final_pass"], "report": str(path)}))
    return 0 if report["final_pass"] else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-url")
    p.add_argument("--model")
    p.add_argument("--tokenizer", type=Path, help="Local tokenizer.json file or checkpoint directory")
    p.add_argument("--template", type=Path, help="Optional local template whose hash is recorded, not claimed server-verified")
    p.add_argument("--label", default="unlabeled")
    p.add_argument("--api-key-env", default="VLLM_API_KEY")
    p.add_argument("--tokenize-path", help="Override endpoint path; default tries /tokenize then /v1/tokenize on404/405")
    p.add_argument("--timeout", type=float, default=20)
    p.add_argument("--strict-tools", action="store_true", help="Render strict:true tool definition; not a constrained-generation test")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--compare", type=Path, nargs=2, metavar=("REPORT_A", "REPORT_B"))
    a = p.parse_args()
    if a.compare:
        return compare_reports(a)
    if not a.base_url or not a.model or not a.tokenizer:
        p.error("--base-url, --model and --tokenizer are required unless --compare is used")
    try:
        return run_probe(a)
    except Exception as exc:
        print(json.dumps({"final_pass": False, "error": redact(str(exc), os.environ.get(a.api_key_env, ""))}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
