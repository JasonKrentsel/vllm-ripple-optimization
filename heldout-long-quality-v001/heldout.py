"""CPU preparation or a bounded held-out pair on an existing private server.

No server lifecycle, cache reset, kernel tuning, or output-speed ranking.
"""
import argparse
import concurrent.futures
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import sys
import threading
import time
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
CONTEXT, CAP, MARGIN = 131072, 4096, 32
TARGET = CONTEXT - CAP - MARGIN
DEFINITIONS = [
    {"id": "final_heldout_checksum_a_26473919", "split": "heldout", "kind": "checksum", "seed": 26473919},
    {"id": "final_heldout_checksum_b_48270583", "split": "heldout", "kind": "checksum", "seed": 48270583},
]


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    def safe(item):
        if type(item) is float and not math.isfinite(item):
            return {"nonfinite_float": repr(item)}
        if isinstance(item, dict):
            return {k: safe(v) for k, v in item.items()}
        if isinstance(item, (list, tuple)):
            return [safe(v) for v in item]
        return item
    Path(path).write_text(json.dumps(safe(value), indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def dependencies(root):
    root = Path(root).resolve()
    lock = json.loads((HERE / "source-lock.json").read_text())
    for relative, expected in lock["root_source_sha256"].items():
        if sha(root / relative) != expected:
            raise ValueError("Frozen dependency differs: " + relative)
    for relative, expected in lock["package_sha256"].items():
        if sha(HERE / relative) != expected:
            raise ValueError("Held-out package differs: " + relative)
    sys.path[:0] = [str(root / "bench-v3-r2"), str(root / "long-quality-v2")]
    client_module = importlib.import_module("ripple_bench")
    telemetry_module = importlib.import_module("telemetry")
    fixtures_module = importlib.import_module("quality_fixtures")
    for module, relative in [(client_module, "bench-v3-r2/ripple_bench.py"),
                             (telemetry_module, "bench-v3-r2/telemetry.py"),
                             (fixtures_module, "long-quality-v2/quality_fixtures.py")]:
        if Path(module.__file__).resolve() != root / relative:
            raise ValueError("Unexpected pre-imported module: " + module.__name__)
    return client_module, telemetry_module, fixtures_module


def tokenizer_hashes(path):
    return {name: sha(Path(path) / name) for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja")}


def token_ids(tokenizer, fixture):
    from collections.abc import Mapping
    ids = tokenizer.apply_chat_template(fixture["messages"], tokenize=True, add_generation_prompt=True,
                                        **fixture["chat_template_kwargs"])
    if isinstance(ids, Mapping):
        ids = ids["input_ids"]
    if callable(getattr(ids, "tolist", None)):
        ids = ids.tolist()
    ids = list(ids)
    if ids and isinstance(ids[0], (list, tuple)):
        if len(ids) != 1:
            raise ValueError("Expected one token sequence")
        ids = list(ids[0])
    if any(type(x) is not int for x in ids):
        raise ValueError("Expected integer token IDs")
    return ids


def validate_pair(tokenizer, fixtures, builder):
    if len(fixtures) != 2:
        raise ValueError("Exactly two frozen fixtures required")
    sequences = []
    for definition, fixture in zip(DEFINITIONS, fixtures):
        if any(fixture.get(k) != v for k, v in definition.items()):
            raise ValueError("Fixture identity differs from frozen definition")
        if (fixture["context_tokens"], fixture["max_tokens"], fixture["margin_tokens"], fixture["prompt_target_tokens"]) != (CONTEXT, CAP, MARGIN, TARGET):
            raise ValueError("Fixture window differs from frozen budget")
        ids = token_ids(tokenizer, fixture)
        if len(ids) != fixture["local_prompt_tokens"] or not TARGET - 256 <= len(ids) <= TARGET:
            raise ValueError("Actual local prompt length outside reserved window")
        if fixture["chat_template_kwargs"] != builder.TEMPLATE_KWARGS or fixture["schema"] != builder.schema_for("checksum"):
            raise ValueError("Template/schema differs from frozen builder")
        sequences.append(ids)
    common = next((i for i, (a, b) in enumerate(zip(*sequences)) if a != b), min(map(len, sequences)))
    if common >= 256 or fixtures[0]["messages"] == fixtures[1]["messages"]:
        raise ValueError("Pair has excessive shared prefix")
    return {"pass": True, "prompt_tokens": list(map(len, sequences)), "shared_prefix_tokens": common,
            "reserved_total_tokens": [len(x) + CAP for x in sequences]}


def strict_answer(content, expected):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    try:
        value = json.loads(content or "", object_pairs_hook=pairs,
                           parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))
    except (ValueError, TypeError):
        return False
    return (type(value) is dict and set(value) == set(expected)
            and all(type(value[k]) is int and value[k] == v for k, v in expected.items()))


def assess(fixture, response):
    metrics = response["metrics"]
    usage = metrics.get("usage") or {}
    prompt, completion, total = (usage.get(k) for k in ("prompt_tokens", "completion_tokens", "total_tokens"))
    window = (all(type(x) is int for x in (prompt, completion, total))
              and prompt == fixture["local_prompt_tokens"]
              and TARGET - 256 <= prompt <= TARGET
              and 0 < completion <= CAP and total == prompt + completion <= CONTEXT)
    exact = strict_answer(response["message"].get("content"), fixture["expected"])
    if metrics.get("error") or metrics.get("saw_done") is not True:
        status, reason = "error", "Transport failed or missing stream terminator"
    elif metrics.get("finish_reason") == "length":
        status, reason = "inconclusive", "Natural output exhausted reserve"
    elif metrics.get("finish_reason") != "stop":
        status, reason = "error", "Unexpected finish reason"
    elif not window:
        status, reason = "invalid", "Server usage does not match prepared window"
    elif not exact:
        status, reason = "fail", "Whole final answer failed exact JSON oracle"
    else:
        status, reason = "pass", "Natural exact answer within prepared window"
    return {"id": fixture["id"], "status": status, "reason": reason, "pass": status == "pass",
            "strict_json_oracle_pass": exact, "actual_window_pass": window,
            "usage": usage, "finish_reason": metrics.get("finish_reason"),
            "speculation_active": metrics.get("speculation_active"),
            "speculative_decoding": metrics.get("speculative_decoding"),
            "speculative_decoding_normalization": metrics.get("speculative_decoding_normalization")}


def interruption_gate(samples, engine):
    from telemetry import normalized_server_metrics
    maps = [normalized_server_metrics(s.get("server", {}), engine)["interruption_counters"] for s in samples]
    keys = set().union(*(m.keys() for m in maps)) if maps else set()
    kind = "preemption" if engine == "vllm" else "retraction"
    if not keys:
        return {"status": "unverified_missing", "kind": kind, "zero_observed": None, "deltas": {},
                "note": "Missing counters are not zero; SGLang may omit an uncreated metric series."}
    if len(maps) < 2 or any(set(m) != keys for m in maps):
        return {"status": "invalid_coverage", "kind": kind, "zero_observed": None, "deltas": {}}
    deltas = {}
    for key in sorted(keys):
        values = [m[key] for m in maps]
        if any(type(x) not in (int, float) or not math.isfinite(x) or x < 0 or x != int(x) for x in values):
            return {"status": "invalid_values", "kind": kind, "zero_observed": None, "deltas": {}}
        if any(b < a for a, b in zip(values, values[1:])):
            return {"status": "counter_reset", "kind": kind, "zero_observed": None, "deltas": {}}
        deltas[key] = values[-1] - values[0]
    zero = all(x == 0 for x in deltas.values())
    return {"status": "pass" if zero else "fail", "kind": kind, "zero_observed": zero, "deltas": deltas}


def overlap_evidence(responses, samples, engine):
    from telemetry import normalized_server_metrics
    intervals = []
    for response in responses:
        m = response["metrics"]
        values = [m.get(k) for k in ("wall_started_unix", "first_output_delta_s", "last_output_delta_s")]
        if any(type(x) not in (int, float) or not math.isfinite(x) for x in values):
            return {"decode_intersection_s": None, "running_samples_inside": 0, "observed_two_running": False}
        base, first, last = values
        intervals.append((base + first, base + last))
    start, end = max(a for a, _ in intervals), min(b for _, b in intervals)
    count = sum(start <= s.get("wall_unix", -1) <= end and
                (normalized_server_metrics(s.get("server", {}), engine)["running_requests"] or 0) >= 2 for s in samples) if end > start else 0
    return {"decode_intersection_s": max(0, end-start), "running_samples_inside": count,
            "observed_two_running": count > 0,
            "note": "Diagnostic overlap only. Natural short outputs can finish without sampled overlap; no padding or concurrency proof is inferred."}


def prepare(args, client_module, builder):
    out = Path(args.output)
    if out.exists():
        raise ValueError("Use a fresh preparation directory")
    tokenizer = client_module.get_tokenizer(args.tokenizer)
    fixtures = [builder.make_fixture(tokenizer, definition, CONTEXT, CAP, MARGIN) for definition in DEFINITIONS]
    audit = validate_pair(tokenizer, fixtures, builder)
    out.mkdir(parents=True)
    save(out / "fixtures.json", fixtures)
    save(out / "manifest.json", {"package": HERE.name, "source_lock_sha256": sha(HERE / "source-lock.json"),
                                "fixtures_sha256": sha(out / "fixtures.json"), "tokenizer_sha256": tokenizer_hashes(args.tokenizer),
                                "audit": audit, "scope": "CPU-only preparation; no endpoint or GPU access."})
    return {"pass": True, "prepared": str(out), "audit": audit}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Redirects are disabled for private held-out requests")


def run(args, client_module, telemetry_module, builder):
    out, prepared = Path(args.output), Path(args.prepared)
    if out.exists():
        raise ValueError("Use a fresh result directory")
    parsed = urllib.parse.urlsplit(args.base_url)
    if (parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "::1") or parsed.port is None
            or parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise ValueError("Require literal private loopback HTTP origin with explicit port")
    if not os.environ.get(args.api_key_env):
        raise ValueError("API key environment variable is unset")
    manifest = json.loads((prepared / "manifest.json").read_text())
    if manifest["source_lock_sha256"] != sha(HERE / "source-lock.json") or manifest["fixtures_sha256"] != sha(prepared / "fixtures.json"):
        raise ValueError("Prepared source/fixture hash mismatch")
    if manifest["tokenizer_sha256"] != tokenizer_hashes(args.tokenizer):
        raise ValueError("Tokenizer/template changed after preparation")
    tokenizer = client_module.get_tokenizer(args.tokenizer)
    fixtures = json.loads((prepared / "fixtures.json").read_text())
    audit = validate_pair(tokenizer, fixtures, builder)
    # Recompute each expected answer from its frozen seed; do not accept edited oracles.
    import random
    for fixture in fixtures:
        rng = random.Random(fixture["seed"])
        a, b, c = [rng.randrange(11, 100) for _ in range(3)]
        if fixture["expected"] != {"early": a, "middle": b, "late": c, "checksum": 3*a+2*b+c}:
            raise ValueError("Prepared expected answer differs from frozen seed")
    out.mkdir(parents=True)
    save(out / "run-manifest.json", {"source_lock_sha256": sha(HERE / "source-lock.json"),
                                    "prepared_manifest_sha256": sha(prepared / "manifest.json"),
                                    "fixtures_sha256": sha(prepared / "fixtures.json"),
                                    "tokenizer_sha256": tokenizer_hashes(args.tokenizer),
                                    "server_manifest_sha256": sha(args.server_manifest),
                                    "cache_label": args.cache_label,
                                    "cache_evidence_sha256": sha(args.cache_evidence) if args.cache_evidence else None,
                                    "cache_state_verification": "Caller-supplied evidence; this runner never resets caches.",
                                    "engine": args.engine, "base_url": args.base_url, "model": args.model,
                                    "schema_mode": args.schema, "audit": audit})
    urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()))
    client = client_module.Client(args.base_url, args.model, args.api_key_env, args.timeout, tokenizer, args.engine)
    barrier = threading.Barrier(2)
    with telemetry_module.Telemetry(client, out / "telemetry.jsonl") as telemetry:
        deadline = time.monotonic() + 20
        while len(telemetry.samples) < 2 and time.monotonic() < deadline:
            time.sleep(0.05)
        if len(telemetry.samples) < 2:
            raise RuntimeError("Could not collect idle preflight samples; no requests started")
        for sample in telemetry.samples[-2:]:
            normalized = telemetry_module.normalized_server_metrics(sample.get("server", {}), args.engine)
            if any(type(normalized.get(name)) not in (int, float) or normalized[name] != 0
                   for name in ("running_requests", "waiting_requests")):
                raise RuntimeError("Endpoint not demonstrably idle; no requests started")
        def job(fixture):
            extra = {"chat_template_kwargs": fixture["chat_template_kwargs"]}
            if args.schema:
                extra["response_format"] = {"type": "json_schema", "json_schema": {"name": "archive_answer", "strict": True, "schema": fixture["schema"]}}
            return client.chat(fixture["messages"], out / fixture["id"], CAP, 0, extra=extra, barrier=barrier)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(job, fixtures))
        time.sleep(0.6)
    results = [assess(f, r) for f, r in zip(fixtures, responses)]
    monitoring = telemetry.summary()
    peak = max((max(s["gpu_memory_used_bytes"], s.get("gpu_memory_nvml_reported_used_bytes", 0))
                for s in telemetry.samples if s.get("gpu_memory_source") == "nvml_total_minus_free"), default=None)
    memory_pass = monitoring["primary_memory_evidence_complete"] and peak is not None and peak < 70_000_000_000
    interruptions = interruption_gate(telemetry.samples, args.engine)
    quality = all(r["pass"] for r in results)
    active_speculation = all(r["speculation_active"] is True for r in results)
    passed = quality and memory_pass and active_speculation and interruptions["status"] == "pass"
    conditional = quality and memory_pass and active_speculation and args.engine == "sglang" and interruptions["status"] == "unverified_missing"
    status = "pass" if passed else "conditional_pass_missing_retraction_counter" if conditional else "not_qualified"
    report = {"pass": passed, "status": status, "quality_pass": quality, "memory_pass": memory_pass,
              "active_speculation_both": active_speculation, "results": results, "telemetry": monitoring,
              "sampled_peak_max_used_total_minus_free_bytes": peak, "interruption_gate": interruptions,
              "overlap": overlap_evidence(responses, telemetry.samples, args.engine),
              "schema_mode": args.schema, "concurrency_submitted": 2,
              "scope": "Held-out feature/quality gate only, not output-speed ranking. Natural EOS; no forced length. Memory sampled; primary guard must remain active. Exclusive traffic required for server-wide counters."}
    save(out / "summary.json", report)
    # Frozen Client never persists Authorization headers; redact any anomalous
    # server reflection from artifact text without exposing the credential.
    secret = os.environ[args.api_key_env]
    redacted = []
    for path in out.rglob("*"):
        if path.is_file() and path.suffix in (".json", ".jsonl"):
            content = path.read_text(encoding="utf-8")
            if secret in content:
                path.write_text(content.replace(secret, "[REDACTED_CREDENTIAL]"), encoding="utf-8")
                redacted.append(path.relative_to(out).as_posix())
    if redacted:
        save(out / "credential-redactions.json", {"files": redacted, "raw_evidence_modified_for_credential_reflection": True})
    return {"pass": passed, "status": status, "quality_pass": quality, "memory_pass": memory_pass,
            "output": str(out), "interruption_status": interruptions["status"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["prepare", "run"])
    parser.add_argument("--root", required=True)
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--prepared")
    parser.add_argument("--engine", choices=["vllm", "sglang"])
    parser.add_argument("--base-url")
    parser.add_argument("--model", default="ripple")
    parser.add_argument("--api-key-env", default="VLLM_API_KEY")
    parser.add_argument("--server-manifest")
    parser.add_argument("--cache-label")
    parser.add_argument("--cache-evidence")
    parser.add_argument("--schema", action="store_true")
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()
    if not 1 <= args.timeout <= 1800:
        parser.error("timeout must be between 1 and 1800 seconds")
    if args.mode == "run" and not all([args.prepared, args.engine, args.base_url, args.server_manifest, args.cache_label]):
        parser.error("run requires prepared, engine, base-url, server-manifest, cache-label")
    client_module, telemetry_module, builder = dependencies(args.root)
    result = prepare(args, client_module, builder) if args.mode == "prepare" else run(args, client_module, telemetry_module, builder)
    print(json.dumps(result, allow_nan=False))
    return 0 if result["pass"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
