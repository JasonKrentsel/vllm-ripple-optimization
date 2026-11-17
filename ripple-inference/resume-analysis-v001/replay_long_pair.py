"""One pinned vLLM long-pair cold run followed by exact-prompt replay, no restart.

Primary-agent execution only. This wrapper does not alter server configuration.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HELPER_SHA = "dae4399cd1d9197a21e050e4b4977fb19c0d14b788abf760767fd48330125579"
VALIDATOR_SHA = "e818b511d3b7765f5561abe1c0655ec04c59044a963f5390f805e99c9e349bc3"
PLAN_SHA = "58f1c11ff2b8628d7631606c7a3bb1897480b90e8886e2c277aef0c5489e5411"
STRICT_SHA = {"stream_speed.py": "50fa81897710a207ded2828f85530fd631de4abe6cba9d363e8746bc2b63e0dd",
              "stream_speed_v1.py": "be671e9d2c2104ef93bfea5153e767887414ccde40f2dc2451920f2c14de3ce4"}
COLD_LABEL = "matrix002-local-cache-reset-per-group"
WARM_LABEL = "matrix003-exact-prompt-replay-no-reset-after-cold"
ROLES = ("general", "coding", "reasoning-short", "reasoning-long")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def load_helper(path):
    if sha(path) != HELPER_SHA:
        raise ValueError("Cache helper bytes differ from reviewed deployed version; materialize exact inputs")
    spec = importlib.util.spec_from_file_location("reviewed_replay_cache", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def input_hashes(args, helper):
    root, plan, prepared = Path(args.root), Path(args.plan), Path(args.prepared_dir)
    if sha(Path(args.helper_file)) != HELPER_SHA or sha(args.validator_file) != VALIDATOR_SHA:
        raise ValueError("Helper/validator revision changed")
    if sha(plan / "source-manifest.json") != PLAN_SHA:
        raise ValueError("Expected immutable plan003 manifest")
    helper.verify_package(root, plan)
    for name, expected in STRICT_SHA.items():
        if sha(root / "bench-v3-r2" / name) != expected:
            raise ValueError("Strict analyzer differs: " + name)
    audit = read(prepared / "prepared-audit.json")
    if audit.get("pass") is not True or audit.get("audit_sha256") != sha(plan / "audit_prepared.py"):
        raise ValueError("Prepared audit failed or auditor differs")
    paths = [Path(args.helper_file), Path(args.validator_file), Path(args.server_manifest), plan / "source-manifest.json", prepared / "prepared-audit.json"]
    for role in ROLES:
        path = prepared / role / "prepared-cases.json"
        recorded = [value for key, value in audit["prepared_sha256"].items() if key.replace("\\", "/").endswith("/" + role + "/prepared-cases.json")]
        if len(recorded) != 1 or sha(path) != recorded[0]:
            raise ValueError("Prepared role/hash mismatch: " + role)
        paths.append(path)
    for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja"):
        path = Path(args.tokenizer) / name
        if sha(path) != audit.get("tokenizer_sha256", {}).get(name):
            raise ValueError("Tokenizer/template differs from prepared audit")
        paths.append(path)
    return {str(path.resolve()): sha(path) for path in paths}


def selected_prepared(args):
    context = args.stage.split("-")[1]
    groups = [group for group in read(Path(args.prepared_dir) / "reasoning-long/prepared-cases.json")
              if group.get("category") == "reasoning" and group.get("context") == context and group.get("concurrency") == 2]
    if len(groups) != 1 or len(groups[0].get("requests", [])) != 2:
        raise ValueError("Exactly one frozen independent long c2 group is required")
    return groups


def checked_transitions(helper, named_snapshots):
    transitions = []
    for (first_name, first), (last_name, last) in zip(named_snapshots, named_snapshots[1:]):
        deltas = helper.compare_counters(first, last, "vllm")
        transitions.append({"before": first_name, "after": last_name, "counter_deltas": deltas})
        if not deltas or any(row["coverage"] != "both" or row["delta"] < 0 for row in deltas):
            raise ValueError("Observed counter coverage/reset within " + first_name + " → " + last_name)
    return transitions


def stage_payloads(stage, expected, label):
    prepared, manifest = read(stage / "prepared-cases.json"), read(stage / "manifest.json")
    if prepared != expected or manifest["args"].get("cache_label") != label:
        raise ValueError("Actual prepared group or truthful cache label differs")
    group = prepared[0]
    payloads = [read(stage / group["id"] / ("request_" + str(lane)) / "request.json") for lane in range(2)]
    for lane, payload in enumerate(payloads):
        fixture = group["requests"][lane]
        if (payload.get("messages") != fixture["messages"] or payload.get("max_tokens") != fixture["max_tokens"]
                or payload.get("temperature") != 0 or payload.get("stream") is not True
                or payload.get("stream_options") != {"include_usage": True, "continuous_usage_stats": True}):
            raise ValueError("Actual payload differs from prepared workload or cumulative usage controls")
    return payloads


def strict_pass(stage, validation):
    summary = read(stage / "summary.json")
    report = read(validation)
    telemetry = summary.get("telemetry", {})
    peak = telemetry.get("sampled_peak_gpu_memory_bytes")
    if (report.get("pass") is not True or report.get("validator_sha256") != VALIDATOR_SHA
            or report.get("reviewed_analyzer_hashes") != STRICT_SHA
            or telemetry.get("primary_memory_source") != "nvml_total_minus_free"
            or telemetry.get("primary_memory_evidence_complete") is not True
            or type(peak) is not int or not 0 < peak < 70000000000):
        raise ValueError("Strict stream/quality/memory gate did not pass")
    # The validator is executed synchronously against these exact stage bytes.
    for path, expected in report["raw_source_sha256"].items():
        if sha(path) != expected:
            raise ValueError("Strict validator source changed before qualification")
    return {"strict_sha256": sha(validation), "sampled_peak_bytes": peak,
            "primary_aggregate_phase_tps": summary["groups"][0].get("primary_aggregate_phase_tps"),
            "requests": [{"lane": item["lane"], "quality": item["quality"], "primary_phase_tps": item["primary_phase_tps"],
                          "completion_tokens": item["metrics"].get("completion_tokens"),
                          "first_output_delta_s": item["metrics"].get("first_output_delta_s"),
                          "local_prompt_tokens": item.get("local_prompt_tokens"),
                          "server_prompt_tokens": item["metrics"].get("usage", {}).get("prompt_tokens"),
                          "reported_cached_prompt_tokens": (item["metrics"].get("usage", {}).get("prompt_tokens_details") or {}).get("cached_tokens")}
                         for item in summary["groups"][0]["requests"]]}


def execute(args, helper, http=None, runner=subprocess.run, sleep=time.sleep):
    out = Path(args.output).resolve()
    if out.exists():
        raise ValueError("Use a fresh pair directory; neither cold nor warm artifacts may be overwritten")
    args = copy.copy(args)
    for name in ("root", "plan", "prepared_dir", "tokenizer", "server_manifest", "helper_file", "validator_file"):
        setattr(args, name, str(Path(getattr(args, name)).resolve()))
    args.engine, args.admin_key_env = "vllm", None
    if args.stage not in ("reasoning-32k-c2", "reasoning-128k-c2"):
        raise ValueError("Only the frozen long c2 scheduling stages are allowed")
    origin = helper.loopback_url(args.base_url)
    key = os.environ.get(args.api_key_env)
    if not key:
        raise ValueError("Required API key environment variable is unset")
    original_hashes = input_hashes(args, helper)
    expected = selected_prepared(args)
    out.mkdir(parents=True)
    report = {"pass": False, "stage": args.stage, "wrapper_sha256": sha(__file__), "input_sha256": original_hashes,
              "cold_label": COLD_LABEL, "replay_label": WARM_LABEL, "warm_started": False,
              "scope": "One cold long pair then exact-prompt replay. No restart or second reset. Sampled memory; external guard and exclusive traffic required. Warm hit evidence is aggregate, not proof that both lanes hit completely."}
    http = http or helper.LocalHTTP(origin, key)
    warm = out / "warm"
    evidence = out / "warm-cache-evidence"
    evidence.mkdir()
    snapshots = {}

    def redact(text):
        return text.replace(key, "[REDACTED_CREDENTIAL]")

    def save(path, value):
        path.write_text(redact(json.dumps(value, indent=2, allow_nan=False)) + "\n", encoding="utf-8")

    def capture(name):
        reply = http.request("/metrics")
        save(evidence / (name + "-http.json"), {k: v for k, v in reply.items() if k != "body"})
        (evidence / (name + ".prom")).write_text(redact(reply["body"]), encoding="utf-8")
        if reply["status"] != 200:
            raise ValueError("Warm metrics request failed")
        snapshot = helper.parse_metrics(reply["body"], "vllm")
        helper.require_idle(snapshot, "vllm")
        snapshots[name] = snapshot
        save(evidence / (name + "-selected.json"), snapshot)
        return snapshot

    def unchanged():
        if input_hashes(args, helper) != original_hashes:
            raise ValueError("Pinned workload/tokenizer/server inputs changed during replay sequence")

    def validate(stage, label):
        target = out / ("strict-" + label + ".json")
        command = [args.python, "-B", args.validator_file, "--stage-dir", str(stage),
                   "--strict-dir", str(Path(args.root) / "bench-v3-r2"), "--output", str(target)]
        with (out / ("strict-" + label + ".log")).open("w", encoding="utf-8") as log:
            result = runner(command, stdout=log, stderr=subprocess.STDOUT, check=False)
        if result.returncode != 0:
            raise ValueError(label + " strict validation failed; preserve this stage")
        return strict_pass(stage, target)

    try:
        cold_args = copy.copy(args)
        cold_args.run_dir = str(out / "cold")
        cold_report, cold_evidence = helper.execute(cold_args, http=http, runner=runner, sleep=sleep)
        report["cold_cache_pass"] = cold_report.get("pass") is True
        if not report["cold_cache_pass"]:
            raise ValueError("Cold controller failed; no replay started")
        cold_names = ("before-idle", "before-reset", "after-reset", "before-stage", "after-stage", "after-stage-settled")
        cold_snapshots = [(name, helper.parse_metrics((cold_evidence / (name + ".prom")).read_text(), "vllm")) for name in cold_names]
        report["cold_counter_transitions"] = checked_transitions(helper, cold_snapshots)
        cold_stage = out / "cold" / ("matrix003-" + args.stage)
        report["cold"] = validate(cold_stage, "cold")
        cold_payloads = stage_payloads(cold_stage, expected, COLD_LABEL)
        report["cold_payload_sha256"] = [identity(payload) for payload in cold_payloads]
        unchanged()
        cold_final = helper.parse_metrics((cold_evidence / "after-stage-settled.prom").read_text(), "vllm")
        if not helper.selected_values(cold_final, ("process_start_time_seconds",)):
            raise ValueError("Process identity metric missing after cold stage; no replay started")
        first = capture("before-replay-idle")
        sleep(args.settle_seconds)
        before = capture("before-replay")
        selected = lambda snapshot: helper.selected_values(snapshot, helper.COUNTERS["vllm"] + ("process_start_time_seconds",))
        if selected(cold_final) != selected(first) or selected(first) != selected(before):
            raise ValueError("Counters/process changed between cold completion and replay; no replay started")
        warm.mkdir()
        env = dict(os.environ, ROOT=args.root, PLAN=args.plan, PREP=args.prepared_dir, RUN_DIR=str(warm),
                   ENGINE="vllm", BASE_URL=origin, MODEL=args.model, PYTHON=args.python,
                   TOKENIZER=args.tokenizer, SERVER_INPUTS=args.server_manifest, CACHE_LABEL=WARM_LABEL, VLLM_API_KEY=key)
        command = [args.bash, str(Path(args.plan) / "commands.sh"), args.stage]
        report.update(warm_started=True, warm_started_unix=time.time(), warm_command=command)
        save(out / "summary.json", report)
        with (out / "warm-stage.log").open("w", encoding="utf-8") as log:
            result = runner(command, env=env, stdout=log, stderr=subprocess.STDOUT, check=False)
        report.update(warm_returncode=result.returncode, warm_finished_unix=time.time())
        after = capture("after-replay")
        sleep(args.settle_seconds)
        settled = capture("after-replay-settled")
        report["warm_counter_transitions"] = checked_transitions(helper, [("before-replay", before), ("after-replay", after), ("after-replay-settled", settled)])
        report["post_return_counter_change_observed"] = any(row["delta"] > 0 for row in report["warm_counter_transitions"][-1]["counter_deltas"])
        report["post_return_counter_change_note"] = "Increases after the child returned may be delayed metrics or intervening traffic; exclusive ownership is required. They are not silently attributed to a lane."
        deltas = helper.compare_counters(before, settled, "vllm")
        report["warm_counter_deltas"] = deltas
        if not deltas or any(item["coverage"] != "both" or item["delta"] < 0 for item in deltas):
            raise ValueError("Warm counter coverage disappeared/reset")
        starts = [helper.selected_values(snapshot, ("process_start_time_seconds",)) for snapshot in [cold_final, *snapshots.values()]]
        report["process_continuity"] = "passed" if all(starts) and all(item == starts[0] for item in starts) else "unavailable" if not any(starts) else "failed"
        if report["process_continuity"] != "passed":
            raise ValueError("Server process identity changed or is unavailable")
        report["positive_device_cache_hit_delta_observed"] = any(json.loads(item["series"])[0] == "vllm:prefix_cache_hits_total" and item["delta"] > 0 for item in deltas)
        if result.returncode != 0:
            raise ValueError("Warm workload failed; preserve its raw artifacts")
        warm_stage = warm / ("matrix003-" + args.stage)
        report["warm"] = validate(warm_stage, "warm")
        counts = [item["reported_cached_prompt_tokens"] for item in report["warm"]["requests"]]
        report["both_lanes_reported_positive_cached_tokens"] = all(value > 0 for value in counts) if all(type(value) is int and value >= 0 for value in counts) else None
        replay_payloads = stage_payloads(warm_stage, expected, WARM_LABEL)
        report["warm_payload_sha256"] = [identity(payload) for payload in replay_payloads]
        report["exact_payload_identity_pass"] = replay_payloads == cold_payloads
        if not report["exact_payload_identity_pass"]:
            raise ValueError("Cold/replay actual payload differs")
        unchanged()
        report["pass"] = True
        report["warm_cache_effect_status"] = "observed_positive_device_hits" if report["positive_device_cache_hit_delta_observed"] else "replay_completed_but_no_positive_hit_evidence"
    except Exception as error:
        report["error"] = str(error)
        if report["warm_started"] and "after-replay" not in snapshots:
            try:
                capture("after-replay-error")
            except Exception as capture_error:
                report["final_metrics_error"] = str(capture_error)
    finally:
        report["finished_unix"] = time.time()
        save(out / "summary.json", report)
    return json.loads(redact(json.dumps(report, allow_nan=False)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("reasoning-32k-c2", "reasoning-128k-c2"), required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--plan", required=True)
    parser.add_argument("--prepared-dir", required=True)
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("--server-manifest", required=True)
    parser.add_argument("--helper-file", required=True)
    parser.add_argument("--validator-file", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--model", default="ripple")
    parser.add_argument("--api-key-env", default="VLLM_API_KEY")
    parser.add_argument("--bash", default="bash")
    parser.add_argument("--settle-seconds", type=float, default=1)
    args = parser.parse_args()
    if not math.isfinite(args.settle_seconds) or not .1 <= args.settle_seconds <= 10:
        parser.error("settle-seconds must be finite and within0.1–10")
    report = execute(args, load_helper(args.helper_file))
    print(json.dumps({key: report.get(key) for key in ("pass", "stage", "warm_started", "warm_cache_effect_status", "error")}))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
