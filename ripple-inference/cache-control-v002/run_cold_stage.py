"""Reset an idle local cache, record evidence, then run one frozen matrix stage.

No server lifecycle operations. vLLM's reset route is NOT API-key protected at
the pinned revision; literal loopback and exclusive primary-agent ownership are
required. This program sends credentials but makes no admin-auth claim for it.
"""
import argparse
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

STAGES = {
    "general-short-c1", "coding-short-c1", "general-short-c2", "coding-short-c2",
    "reasoning-short-c1", "reasoning-short-c2", "reasoning-32k-c2", "reasoning-128k-c2",
}
ACTIVITY = {
    "vllm": ("vllm:num_requests_running", "vllm:num_requests_waiting"),
    "sglang": ("sglang:num_running_reqs", "sglang:num_queue_reqs", "sglang:num_grammar_queue_reqs"),
}
COUNTERS = {
    "vllm": ("vllm:prefix_cache_queries_total", "vllm:prefix_cache_hits_total", "vllm:external_prefix_cache_queries_total", "vllm:external_prefix_cache_hits_total"),
    "sglang": ("sglang:prefill_effective_tokens_total", "sglang:cached_tokens_total", "sglang:prompt_tokens_total"),
}
GAUGES = ("sglang:cache_hit_rate", "process_start_time_seconds")
LINE = re.compile(r'^([a-zA-Z_:][a-zA-Z0-9_:]*)(\{.*\})?\s+(\S+)(?:\s+\S+)?(?:\s+#.*)?$')
LABEL = re.compile(r'([a-zA-Z_][a-zA-Z0-9_]*)="((?:\\.|[^"\\])*)"')


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def loopback_url(value):
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme not in ("http", "https") or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("", "/"):
        raise ValueError("Require a plain literal-loopback HTTP(S) origin with no credentials/path/query")
    try:
        address = ipaddress.ip_address(parsed.hostname)
    except ValueError as error:
        raise ValueError("Use literal 127.0.0.1 or ::1, not a DNS hostname") from error
    if str(address) not in ("127.0.0.1", "::1") or parsed.port is None or not 1 <= parsed.port <= 65535:
        raise ValueError("Require 127.0.0.1 or ::1 and an explicit TCP port")
    return value.rstrip("/")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        return None


class LocalHTTP:
    def __init__(self, origin, key, admin_key=None):
        self.origin, self.key, self.admin_key = loopback_url(origin), key, admin_key or key
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, path, method="GET", credential="normal"):
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("Relative local endpoint required")
        key = self.admin_key if credential == "admin" else self.key
        headers = {} if credential == "none" else {"Authorization": "Bearer " + key}
        request = urllib.request.Request(self.origin + path, data=b"" if method == "POST" else None, headers=headers, method=method)
        started = time.time()
        try:
            response = self.opener.open(request, timeout=15)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            body = response.read().decode("utf-8", errors="replace")
            return {"path": path, "method": method, "status": response.code, "started_unix": started,
                    "finished_unix": time.time(), "body": body,
                    "headers": {key: response.headers.get(key) for key in ("Content-Type", "Date", "Server") if response.headers.get(key)}}


def parse_metrics(body, engine):
    selected, errors = [], []
    wanted = set(ACTIVITY[engine] + COUNTERS[engine] + GAUGES)
    for raw in body.splitlines():
        if not raw or raw.startswith("#"):
            continue
        name = re.split(r'[\s{]', raw, maxsplit=1)[0]
        if name not in wanted:
            continue
        match = LINE.fullmatch(raw)
        if not match:
            errors.append("Malformed selected metric line: " + name)
            continue
        label_text = (match[2] or "{}")[1:-1]
        labels, cursor = {}, 0
        try:
            for label in LABEL.finditer(label_text):
                if label_text[cursor:label.start()].strip() not in ("", ",") or label[1] in labels:
                    raise ValueError("Malformed/duplicate labels")
                labels[label[1]] = json.loads('"' + label[2] + '"')
                cursor = label.end()
            if label_text[cursor:].strip():
                raise ValueError("Malformed trailing labels")
            number = float(match[3])
            if not math.isfinite(number) or number < 0:
                raise ValueError("Nonfinite or negative selected metric")
        except (ValueError, TypeError):
            errors.append("Invalid selected metric: " + name)
            continue
        identity = json.dumps([name, sorted(labels.items())], separators=(",", ":"))
        if any(row["identity"] == identity for row in selected):
            errors.append("Duplicate selected series: " + name)
        selected.append({"name": name, "labels": labels, "value": number, "identity": identity})
    return {"series": selected, "errors": errors}


def require_idle(snapshot, engine):
    if snapshot["errors"]:
        raise RuntimeError("Malformed selected metrics; refusing reset/stage")
    for name in ACTIVITY[engine]:
        series = [row for row in snapshot["series"] if row["name"] == name]
        if not series or any(row["value"] != 0 for row in series):
            raise RuntimeError("Activity metric missing or nonzero: " + name)
    require_cache_counters(snapshot, engine)


def require_cache_counters(snapshot, engine):
    if engine == "vllm":
        groups = []
        for name in COUNTERS[engine][:2]:
            labels = {json.dumps(sorted(row["labels"].items())) for row in snapshot["series"] if row["name"] == name}
            if not labels:
                raise RuntimeError("Required cumulative cache counter missing: " + name)
            groups.append(labels)
        if groups[0] != groups[1]:
            raise RuntimeError("Query/hit counter label coverage differs")
    else:
        modes = {}
        for row in snapshot["series"]:
            if row["name"] == "sglang:prefill_effective_tokens_total":
                labels = dict(row["labels"])
                mode = labels.pop("mode", None)
                modes.setdefault(json.dumps(sorted(labels.items())), set()).add(mode)
        if not modes or any(value != {"input", "device_hit", "host_hit", "storage_hit"} for value in modes.values()):
            raise RuntimeError("Required four preseeded SGLang effective-prefill modes missing")


def reset_succeeded(engine, response):
    if response["status"] != 200:
        return False
    if engine == "vllm":
        try:
            value = json.loads(response["body"])
        except ValueError:
            return False
        return isinstance(value, dict) and value.get("success") is True
    return response["body"].startswith("Cache flushed.\n")


def selected_values(snapshot, names):
    return {row["identity"]: row["value"] for row in snapshot["series"] if row["name"] in names}


def compare_counters(before, after, engine):
    a, b = selected_values(before, COUNTERS[engine]), selected_values(after, COUNTERS[engine])
    return [{"series": key, "before": a.get(key), "after": b.get(key),
             "delta": b[key] - a[key] if key in a and key in b else None,
             "coverage": "both" if key in a and key in b else "appeared" if key in b else "disappeared"}
            for key in sorted(set(a) | set(b))]


def verify_package(root, plan):
    manifest = json.loads((plan / "source-manifest.json").read_text())
    for relative, expected in manifest["source_hashes_by_deployed_relative_path"].items():
        if sha(root / relative) != expected:
            raise RuntimeError("Frozen source hash mismatch: " + relative)
    for relative, expected in manifest["package_file_sha256"].items():
        if sha(plan / relative) != expected:
            raise RuntimeError("Matrix package hash mismatch: " + relative)


def execute(args, http=None, runner=None, sleep=time.sleep):
    root, plan, prep, run = map(lambda p: Path(p).resolve(), (args.root, args.plan, args.prepared_dir, args.run_dir))
    out = run / ("cache-control-matrix003-" + args.stage)
    if out.exists() or (run / ("matrix003-" + args.stage)).exists():
        raise RuntimeError("Use fresh cache-control and matrix output directories")
    origin = loopback_url(args.base_url)
    key = os.environ.get(args.api_key_env)
    admin_key = os.environ.get(args.admin_key_env) if args.admin_key_env else None
    if not key or (args.admin_key_env and not admin_key):
        raise RuntimeError("Required credential environment variable is unset")
    verify_package(root, plan)
    audit = json.loads((prep / "prepared-audit.json").read_text())
    if audit.get("pass") is not True:
        raise RuntimeError("Prepared CPU audit did not pass")
    if audit.get("audit_sha256") != sha(plan / "audit_prepared.py"):
        raise RuntimeError("Prepared CPU audit was produced by a different auditor revision")
    for relative in ("general/prepared-cases.json", "coding/prepared-cases.json", "reasoning-short/prepared-cases.json", "reasoning-long/prepared-cases.json"):
        current = prep / relative
        recorded = [value for path, value in audit["prepared_sha256"].items()
                    if path.replace("\\", "/").endswith("/" + relative)]
        if len(recorded) != 1 or sha(current) != recorded[0]:
            raise RuntimeError("Prepared fixture hash differs from CPU audit")
    tokenizer = Path(args.tokenizer).resolve()
    for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja"):
        if sha(tokenizer / name) != audit.get("tokenizer_sha256", {}).get(name):
            raise RuntimeError("Tokenizer/template hash differs from prepared CPU audit: " + name)
    server_manifest = Path(args.server_manifest).resolve()
    manifest_hash = sha(server_manifest)
    out.mkdir(parents=True)
    report = {"engine": args.engine, "stage": args.stage, "base_url": origin, "server_manifest_sha256": manifest_hash,
              "matrix_manifest_sha256": sha(plan / "source-manifest.json"), "wrapper_sha256": sha(__file__),
              "tokenizer": str(tokenizer), "tokenizer_sha256": audit["tokenizer_sha256"],
              "reset_confirmed": False, "stage_started": False, "stage_returncode": None, "pass": False,
              "api_key_env": args.api_key_env, "admin_key_env": args.admin_key_env,
              "scope": "Idle local-cache reset evidence, not zero intra-group hits or full benchmark qualification. Requires exclusive primary-agent traffic ownership; no atomic exclusion of other clients.",
              "vllm_reset_authentication": "Not enforced by pinned vLLM API-key middleware; literal loopback only" if args.engine == "vllm" else None}
    http = http or LocalHTTP(origin, key, admin_key)
    runner = runner or subprocess.run
    snapshots = {}

    def redact(text):
        for secret in {key, admin_key} - {None}:
            text = text.replace(secret, "[REDACTED_CREDENTIAL]")
        return text

    def save(path, value):
        path.write_text(redact(json.dumps(value, indent=2, allow_nan=False)) + "\n", encoding="utf-8")

    def capture(name):
        response = http.request("/metrics")
        save(out / (name + "-http.json"), {key: value for key, value in response.items() if key != "body"})
        (out / (name + ".prom")).write_text(redact(response["body"]), encoding="utf-8")
        if response["status"] != 200:
            raise RuntimeError("Metrics request failed")
        snapshot = parse_metrics(response["body"], args.engine)
        snapshots[name] = snapshot
        save(out / (name + "-selected.json"), snapshot)
        return snapshot

    try:
        # These read-only checks validate inference-route auth, not reset-route auth.
        no_key = http.request("/v1/models", credential="none")
        good_key = http.request("/v1/models")
        save(out / "auth-inference-without-key.json", no_key)
        save(out / "auth-inference-with-key.json", good_key)
        if no_key["status"] != 401 or good_key["status"] != 200:
            raise RuntimeError("Expected missing-key401 and valid-key200 on /v1/models")
        first = capture("before-idle")
        require_idle(first, args.engine)
        sleep(args.settle_seconds)
        before = capture("before-reset")
        require_idle(before, args.engine)
        if selected_values(first, COUNTERS[args.engine]) != selected_values(before, COUNTERS[args.engine]):
            raise RuntimeError("Counters changed during idle check; refuse to reset now")
        endpoint = "/reset_prefix_cache?reset_running_requests=false&reset_external=false" if args.engine == "vllm" else "/flush_cache?timeout=0"
        reset = http.request(endpoint, method="POST", credential="admin")
        save(out / "reset-response.json", reset)
        report["reset_confirmed"] = reset_succeeded(args.engine, reset)
        if not report["reset_confirmed"]:
            raise RuntimeError("Cache reset not explicitly confirmed; no stage started")
        after = capture("after-reset")
        require_idle(after, args.engine)
        sleep(args.settle_seconds)
        ready = capture("before-stage")
        require_idle(ready, args.engine)
        if selected_values(after, COUNTERS[args.engine]) != selected_values(ready, COUNTERS[args.engine]):
            raise RuntimeError("Counters changed after reset; possible intervening traffic")
        report["reset_counter_deltas"] = compare_counters(before, ready, args.engine)
        if any(row["coverage"] != "both" or row["delta"] != 0 for row in report["reset_counter_deltas"]):
            raise RuntimeError("Lifetime counters changed across reset; investigate continuity before stage")
        environment = dict(os.environ, ROOT=str(root), PLAN=str(plan), PREP=str(prep), RUN_DIR=str(run),
                           ENGINE=args.engine, BASE_URL=origin, MODEL=args.model, PYTHON=args.python,
                           TOKENIZER=str(tokenizer),
                           SERVER_INPUTS=str(server_manifest), CACHE_LABEL="matrix002-local-cache-reset-per-group",
                           VLLM_API_KEY=key)
        command = [args.bash, str(plan / "commands.sh"), args.stage]
        report.update(stage_started=True, stage_started_unix=time.time(), command=command)
        save(out / "summary.json", report)
        with (out / "stage.log").open("w", encoding="utf-8") as log:
            result = runner(command, env=environment, stdout=log, stderr=subprocess.STDOUT, check=False)
        report.update(stage_returncode=result.returncode, stage_finished_unix=time.time())
        final = capture("after-stage")
        require_idle(final, args.engine)
        sleep(args.settle_seconds)
        settled = capture("after-stage-settled")
        require_idle(settled, args.engine)
        report["stage_counter_deltas"] = compare_counters(ready, settled, args.engine)
        if any(row["coverage"] == "disappeared" or (row["delta"] is not None and row["delta"] < 0) for row in report["stage_counter_deltas"]):
            raise RuntimeError("Counter disappearance/decrease after stage; continuity unqualified")
        identities = [selected_values(value, ("process_start_time_seconds",)) for value in snapshots.values()]
        report["process_start_continuity"] = "passed" if all(identities) and all(value == identities[0] for value in identities) else "unavailable" if not any(identities) else "failed"
        if report["process_start_continuity"] == "failed":
            raise RuntimeError("Process identity changed or disappeared")
        if sha(server_manifest) != manifest_hash:
            raise RuntimeError("Server manifest changed during stage")
        report["pass"] = result.returncode == 0
    except Exception as error:
        report["error"] = str(error)
        # Preserve final metrics even on failure; never retry reset or force it.
        if report["stage_started"] and "after-stage" not in snapshots:
            try:
                capture("after-stage-error")
            except Exception as capture_error:
                report["final_metrics_error"] = str(capture_error)
    finally:
        report["finished_unix"] = time.time()
        save(out / "summary.json", report)
    # The compact CLI result must not re-expose a key reflected in an exception.
    return json.loads(redact(json.dumps(report, allow_nan=False))), out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("vllm", "sglang"), required=True)
    parser.add_argument("--stage", choices=sorted(STAGES), required=True)
    parser.add_argument("--root", default="/workspace/ripple-opt")
    parser.add_argument("--plan", default="/workspace/ripple-opt/matrix-plan-003")
    parser.add_argument("--prepared-dir", default="/workspace/ripple-opt/prepared/matrix-plan-003")
    parser.add_argument("--tokenizer", default="/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4")
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--server-manifest", required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--api-key-env", default="VLLM_API_KEY")
    parser.add_argument("--admin-key-env", help="SGLang admin key when separately configured")
    parser.add_argument("--model", default="ripple")
    parser.add_argument("--python", default="/workspace/ripple-opt/venvs/vllm-cu132-2deea9af9/bin/python")
    parser.add_argument("--bash", default="bash")
    parser.add_argument("--settle-seconds", type=float, default=1.0)
    args = parser.parse_args()
    if not math.isfinite(args.settle_seconds) or not 0.1 <= args.settle_seconds <= 10:
        parser.error("Settle interval must be finite and between0.1 and10 seconds")
    report, out = execute(args)
    print(json.dumps({"output": str(out), "pass": report["pass"], "reset_confirmed": report["reset_confirmed"],
                      "stage_returncode": report["stage_returncode"], "error": report.get("error")}, indent=2))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
