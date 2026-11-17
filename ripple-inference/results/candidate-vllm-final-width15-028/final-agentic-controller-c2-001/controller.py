"""One frozen heldout agentic suite on an explicitly bound, already-owned server."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path("/workspace/ripple-opt")
HISTORICAL_DEADLINE = "2026-11-17T07:09:59Z"
LIMIT = 70_000_000_000
TASK_SHA = "c3c3dcb2a8d266a63af2a97c2deb4242844fc5aff1f1b9073905d7b27d0769c6"
WORKER_SHA = "7b45e098ddadcf0b71ad50794331aca42be9939d70dfa4efe67b8673f5d4e011"
HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def gpu_uuid():
    return subprocess.check_output(["nvidia-smi", "--query-gpu=uuid", "--format=csv,noheader"], text=True, timeout=15).strip()


def run_process(argv, log, timeout):
    """Deadline termination owns only this newly created child process group."""
    if os.name != "posix":
        raise RuntimeError("Production controller requires Linux process-group isolation")
    with Path(log).open("x", encoding="utf-8") as stream:
        child = subprocess.Popen(list(map(str, argv)), stdin=subprocess.DEVNULL, stdout=stream,
                                 stderr=subprocess.STDOUT, start_new_session=True)
        try:
            return {"returncode": child.wait(timeout=timeout), "timed_out": False}
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait(timeout=5)
            return {"returncode": child.returncode, "timed_out": True, "timeout_s": timeout}


def ownership_validator(reset_path):
    # The existing reset script has top-level CLI effects, so load only its
    # pinned, previously reviewed ownership function, never its top-level code.
    tree = ast.parse(Path(reset_path).read_text(encoding="utf-8"))
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "validate_owned_supervisor"]
    if len(selected) != 1 or selected[0].decorator_list:
        raise RuntimeError("Owned reset validator unavailable")
    namespace = {"os": os, "re": re, "json": json, "Path": Path}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(reset_path), "exec"), namespace)
    return namespace["validate_owned_supervisor"]


def bindings(args, root):
    run = root / "runs" / args.run_id
    manifest = Path(args.server_manifest).resolve()
    if manifest.parent != run.resolve() or not manifest.is_file():
        raise RuntimeError("Explicit server manifest must be inside this run")
    if sha(manifest) != args.server_manifest_sha256:
        raise RuntimeError("Explicit server-manifest SHA mismatch")
    source = read(manifest)
    entries = {}
    for row in source["files"]:
        path = str(row["path"]).replace("\\", "/")
        if path in entries:
            raise RuntimeError("Duplicate source-manifest path")
        entries[path] = row["sha256"]
    lock = read(HERE / "source-lock.json")
    required = dict(lock["files"])
    required.update({"final-validation-v002/run_agentic.py": sha(Path(__file__)),
                     "final-validation-v002/source-lock.json": sha(HERE / "source-lock.json")})
    if (required.get("bench-v3-r4-isinstance/tool_worker.py") != WORKER_SHA
            or required.get("matrix-plan-003/agentic-tasks-headroom.json") != TASK_SHA):
        raise RuntimeError("Mandatory worker/task pins differ")
    harness = {p.relative_to(root).as_posix() for p in (root / "bench-v3-r4-isinstance").iterdir() if p.is_file()}
    if harness != {path for path in required if path.startswith("bench-v3-r4-isinstance/")}:
        raise RuntimeError("Versioned harness source closure differs")
    for path, expected in required.items():
        target = (root / path).resolve()
        if not target.is_relative_to(root.resolve()) or sha(target) != expected or entries.get(path) != expected:
            raise RuntimeError("Source bytes or server manifest binding differ: " + path)
    if entries.get(args.run_id + ".json") != sha(root / (args.run_id + ".json")):
        raise RuntimeError("Live launch config is not bound by server inputs")
    if entries.get("serve_guarded.py") != sha(root / "serve_guarded.py"):
        raise RuntimeError("Guard source is not bound by server inputs")
    cfg = read(run / "config.json")
    if cfg != read(root / (args.run_id + ".json")) or cfg.get("run_id") != args.run_id:
        raise RuntimeError("Live config differs from immutable recorded config")
    if cfg.get("base_url") not in ("http://127.0.0.1:8000", "http://localhost:8000"):
        raise RuntimeError("Expected frozen local inference endpoint")
    return {"server_manifest": str(manifest), "server_manifest_sha256": args.server_manifest_sha256,
            "config_sha256": sha(run / "config.json"), "launch_config_sha256": sha(root / (args.run_id + ".json")),
            "guard_sha256": sha(root / "serve_guarded.py"), "source_sha256": required, "base_url": cfg["base_url"]}


def execute(args, *, root=ROOT, runner=run_process, query_gpu=gpu_uuid, now=time.time, validate_owner=None):
    if not re.fullmatch(r"[a-z0-9-]+", args.run_id):
        raise RuntimeError("Unsafe run ID")
    if args.concurrency not in (1, 2) or not re.fullmatch(r"[0-9a-f]{64}", args.server_manifest_sha256):
        raise RuntimeError("Invalid concurrency or explicit manifest hash")
    if not re.fullmatch(r"GPU-[0-9a-fA-F-]+", args.expected_gpu_uuid):
        raise RuntimeError("Explicit GPU UUID required")
    if type(args.max_runtime_seconds) is not int or not 120 <= args.max_runtime_seconds <= 7200:
        raise RuntimeError("Explicit bounded runtime must be 120 through 7200 seconds")
    deadline = now() + args.max_runtime_seconds
    # Keep the venv entry point: resolving a symlink can select system Python.
    python_path = Path(args.python)
    if not python_path.is_absolute() or not python_path.is_file():
        raise RuntimeError("An existing absolute virtual-environment Python entry point is required")
    python = str(python_path)
    bound = bindings(args, root)
    run = root / "runs" / args.run_id
    identity = query_gpu()
    if identity != args.expected_gpu_uuid:
        raise RuntimeError("GPU UUID differs from explicitly assigned GPU")
    validate_owner = validate_owner or ownership_validator(root / "reset_owned_prefix.py")

    def ready(check_deadline=True):
        if check_deadline and now() >= deadline - 30:
            raise RuntimeError("Explicit operator runtime limit reached")
        if bindings(args, root) != bound:
            raise RuntimeError("Immutable run/source binding changed")
        state = read(run / "state.json")
        peak = state.get("sampled_peak_gpu_memory_bytes")
        if (state.get("run_id") != args.run_id or state.get("phase") != "ready"
                or type(peak) is not int or not 0 < peak < LIMIT
                or state.get("memory_limit_bytes") != LIMIT):
            raise RuntimeError("Owned ready state or strict whole-GPU memory gate failed")
        validate_owner(root, args.run_id, state)
        return state

    before = ready()
    prior = None
    if args.concurrency == 1:
        if not args.prior_c2_controller:
            raise RuntimeError("C1 requires explicit reviewed C2 controller summary")
        path = Path(args.prior_c2_controller).resolve()
        if not path.is_relative_to(run.resolve()) or path.name != "summary.json":
            raise RuntimeError("Prior C2 summary must belong to this run")
        prior = read(path)
        if (prior.get("run_id") != args.run_id or prior.get("concurrency") != 2
                or prior.get("benchmark_started") is not True or prior.get("finished_unix") is None
                or prior.get("input_binding") != bound):
            raise RuntimeError("Prior C2 does not bind these exact final inputs")
        prior = {"path": str(path), "sha256": sha(path), "reviewed_by_selecting_this_path": True}
    elif args.prior_c2_controller:
        raise RuntimeError("C2 first use cannot carry a prior-C2 repeat marker")
    role = "first" if args.concurrency == 2 else "repeat"
    label = f"final-heldout-agentic-c{args.concurrency}-{role}"
    out = run / f"final-agentic-controller-c{args.concurrency}-001"
    bench = run / f"final-heldout-agentic-c{args.concurrency}-while-001"
    reset = run / ("prefix-reset-" + label)
    snapshot = run / ("evidence-after-" + label)
    if any(path.exists() for path in (out, bench, reset, snapshot)):
        raise RuntimeError("Preserve existing final-suite evidence; use a new frozen run")
    out.mkdir()
    shutil.copyfile(Path(__file__), out / "controller.py")
    shutil.copyfile(HERE / "source-lock.json", out / "source-lock.json")
    report = {"run_id": args.run_id, "concurrency": args.concurrency, "first_use": role == "first",
              "prior_c2": prior, "gpu_uuid": identity, "input_binding": bound, "state_before": before,
              "deadline_unix": deadline, "max_runtime_seconds": args.max_runtime_seconds,
              "historical_goal_deadline": HISTORICAL_DEADLINE,
              "started_unix": now(), "steps": [], "benchmark_started": False,
              "controller_pass": False, "needs_offline_qualification": True}

    def persist():
        save(out / "summary.json", report)

    def step(name, argv, seconds):
        row = {"name": name, "argv": list(map(str, argv)), "started_unix": now(), "timeout_s": seconds}
        report["steps"].append(row)
        persist()
        try:
            row.update(runner(row["argv"], out / (name + ".log"), seconds))
        except Exception as error:
            row.update(returncode=None, error=type(error).__name__ + ": " + str(error))
        row["finished_unix"] = now()
        persist()
        return row

    auth = [python, root / "run_authenticated.py", python]
    try:
        reset_step = step("reset", auth + [root / "reset_owned_prefix.py", args.run_id, "--label", label], min(60, max(1, deadline - now() - 30)))
        if reset_step.get("returncode") != 0 or reset_step.get("timed_out"):
            raise RuntimeError("Owned idle reset failed; benchmark refused")
        reset_report = read(reset / "summary.json")
        if (reset_report.get("pass") is not True or reset_report.get("reset_confirmed") is not True
                or reset_report.get("run_id") != args.run_id or reset_report.get("label") != label
                or reset_report.get("driver_sha256") != bound["source_sha256"]["reset_owned_prefix.py"]
                or reset_report.get("helper_sha256") != bound["source_sha256"]["cache-control-v002/run_cold_stage.py"]):
            raise RuntimeError("Owned reset did not explicitly confirm success")
        after_reset = ready()
        if after_reset.get("supervisor_pid") != before.get("supervisor_pid") or after_reset.get("server_pid") != before.get("server_pid"):
            raise RuntimeError("Owned process identity changed across reset")
        command = auth + ["-B", root / "bench-v3-r4-isinstance/ripple_bench.py", "bench", "--engine", "vllm",
                   "--base-url", bound["base_url"], "--model", "ripple", "--api-key-env", "VLLM_API_KEY",
                   "--tokenizer", root / "models/RedHatAI/Ripple-65B-Preview-NVFP4", "--tasks-file",
                   root / "matrix-plan-003/agentic-tasks-headroom.json", "--split", "heldout", "--concurrency", str(args.concurrency),
                   "--repeats", "1", "--max-turns", "8", "--max-tokens", "8192", "--temperature", "0", "--timeout", "600",
                   "--memory-limit-bytes", str(LIMIT), "--label", label + "-reset-before-suite", "--output", bench]
        # Model files live next to ripple-opt on these frozen deployments.
        command[command.index("--tokenizer") + 1] = root.parent / "models/RedHatAI/Ripple-65B-Preview-NVFP4"
        report["benchmark_started"] = True
        report["state_after_reset"] = after_reset
        benchmark_step = step("benchmark", command, max(1, deadline - now() - 30))
        report["benchmark_returncode"] = benchmark_step.get("returncode")
        report["benchmark_timed_out"] = benchmark_step.get("timed_out", False)
        report["state_after_benchmark"] = ready(check_deadline=False)
    except Exception as error:
        report["error"] = type(error).__name__ + ": " + str(error)
    finally:
        # Always attempt the existing read-only snapshot after attempted work,
        # even when the benchmark fails, times out, or the guard is no longer ready.
        if (root / "snapshot_evidence.py").is_file() and sha(root / "snapshot_evidence.py") == bound["source_sha256"]["snapshot_evidence.py"]:
            snapshot_step = step("snapshot", [python, root / "snapshot_evidence.py", args.run_id, "--label", "after-" + label], 45)
        else:
            snapshot_step = {"returncode": None, "error": "Pinned snapshot source changed; refused execution"}
            report["steps"].append({"name": "snapshot", **snapshot_step})
        if snapshot_step.get("returncode") != 0 or snapshot_step.get("timed_out"):
            fallback = out / "fallback-snapshot"
            fallback.mkdir()
            for name in ("state.json", "server.log", "gpu-telemetry.jsonl"):
                if (run / name).is_file():
                    shutil.copyfile(run / name, fallback / name)
        if (bench / "summary.json").is_file():
            try:
                summary = read(bench / "summary.json")
                report["raw_benchmark_summary"] = {"path": str(bench / "summary.json"), "sha256": sha(bench / "summary.json"),
                                                   "success_count": summary.get("success_count"), "task_count": summary.get("task_count"),
                                                   "pass": summary.get("pass"), "sampled_memory_limit_pass": summary.get("sampled_memory_limit_pass")}
            except (ValueError, AttributeError, OSError) as error:
                report["summary_error"] = type(error).__name__ + ": " + str(error)
        report["artifact_sha256"] = {path.relative_to(run).as_posix(): sha(path) for folder in (bench, reset, snapshot, out / "fallback-snapshot")
                                    if folder.is_dir() for path in sorted(folder.rglob("*")) if path.is_file()}
        report["finished_unix"] = now()
        report["controller_pass"] = (not report.get("error") and report.get("benchmark_returncode") == 0
                                      and not report.get("benchmark_timed_out") and snapshot_step.get("returncode") == 0
                                      and not snapshot_step.get("timed_out")
                                      and report.get("raw_benchmark_summary", {}).get("pass") is True
                                      and report.get("raw_benchmark_summary", {}).get("task_count") == 12
                                      and report.get("raw_benchmark_summary", {}).get("success_count") == 12
                                      and report.get("raw_benchmark_summary", {}).get("sampled_memory_limit_pass") is True)
        report["scope"] = "Execution/binding evidence only. Preserve original quality results; offline stream/cache/memory/coverage review is still required. No automatic speed ranking or promotion."
        persist()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--server-manifest", required=True, type=Path)
    parser.add_argument("--server-manifest-sha256", required=True)
    parser.add_argument("--expected-gpu-uuid", required=True)
    parser.add_argument("--python", required=True, type=Path)
    parser.add_argument("--concurrency", required=True, type=int, choices=(1, 2))
    parser.add_argument("--max-runtime-seconds", required=True, type=int,
                        help="Explicit suite/controller work limit; read-only snapshot may take another45 seconds")
    parser.add_argument("--prior-c2-controller", type=Path)
    result = execute(parser.parse_args())
    print(json.dumps({key: result[key] for key in ("run_id", "concurrency", "controller_pass", "benchmark_started")}))
    return 0 if result["controller_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
