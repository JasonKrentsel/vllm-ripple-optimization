"""Optional independent-prefix prewarming followed by the frozen capacity runner.

For PRIMARY AGENT execution on an already running candidate only. No server
lifecycle mutation. No automatic retries. All inference is bounded by output
caps/timeouts, but cost and watchdog scheduling remain the primary's concern.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bench"))
from ripple_bench import Client, dump, get_tokenizer, long_context_run
from long_context import make_context
from telemetry import Telemetry
from capacity_evidence import audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8001")
    parser.add_argument("--model", required=True)
    parser.add_argument("--api-key-env")
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--prewarm", action="store_true", help="Explicit warm-prefix scenario; never label this cold")
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--context-tokens", type=int, default=131072)
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--gpu-index", type=int, default=0)
    parser.add_argument("--memory-limit-bytes", type=int, default=70000000000)
    args = parser.parse_args()
    if args.concurrency < 2 or args.max_tokens < 1 or args.context_tokens <= args.max_tokens + 1056 or args.timeout < 1:
        parser.error("Require at least two requests, positive output/timeout, and sufficient prompt budget")
    args.temperature, args.mode = 0, "capacity"
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        parser.error("Use a fresh empty output directory")
    out.mkdir(parents=True, exist_ok=True)
    files = [HERE / "staged_capacity.py", HERE / "capacity_evidence.py"] + sorted((HERE.parent / "bench").glob("*.py"))
    dump(out / "manifest.json", {"args": vars(args), "started_unix": time.time(), "python": sys.version,
                                 "cache_scenario": "prewarm_attempt" if args.prewarm else "no_client_prewarm",
                                 "sha256": {str(p.relative_to(HERE.parent)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
                                 "note": "No client prewarm does not establish cold server state. Preserve separate cache reset/configuration evidence."})
    client = Client(args.base_url, args.model, args.api_key_env, args.timeout, get_tokenizer(args.tokenizer))
    warm_summary = None
    if args.prewarm:
        target = args.context_tokens - args.max_tokens - 32
        warm_responses = []
        with Telemetry(client, out / "warm-telemetry.jsonl", gpu_index=args.gpu_index) as telemetry:
            for i in range(args.concurrency):
                fixture = make_context(client.tokenizer, target, 92501 + 100003 * i)
                response = client.chat(fixture["messages"], out / "prewarm" / str(i), max_tokens=1,
                                       extra={"ignore_eos": True, "min_tokens": 1})
                warm_responses.append(response["metrics"])
                metric = response["metrics"]
                if metric["error"] or not metric["saw_done"] or (metric.get("usage") or {}).get("completion_tokens") != 1:
                    dump(out / "prewarm-failure.json", warm_responses)
                    return 1
        warm_summary = telemetry.summary()
        dump(out / "prewarm-summary.json", {"request_metrics": warm_responses, "telemetry": warm_summary})
        peak = warm_summary["sampled_peak_gpu_memory_bytes"]
        if peak is None or peak > args.memory_limit_bytes:
            dump(out / "prewarm-stop.json", {"reason": "Prewarm memory unavailable or over budget", "peak_bytes": peak})
            return 1
    # Regenerates exactly the same deterministic independent prompts.
    summary = long_context_run(client, out, args)
    samples = [json.loads(line) for line in (out / "telemetry.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    evidence = audit(summary, samples)
    evidence["cache_scenario"] = "prewarm_attempt" if args.prewarm else "no_client_prewarm"
    evidence["prewarm_telemetry"] = warm_summary
    # Preserve any server-reported cached-token evidence without inventing hits.
    evidence["request_usage"] = [m.get("usage") for m in summary["request_metrics"]]
    dump(out / "capacity-evidence.json", evidence)
    print(json.dumps(evidence, indent=2))
    return 0 if evidence["strict_sampled_overlap_gate_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
