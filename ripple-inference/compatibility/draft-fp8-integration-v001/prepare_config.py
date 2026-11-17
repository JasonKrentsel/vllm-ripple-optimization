"""Prepare one immutable trial config from candidate016, without deployment."""

import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    baseline_bytes = args.baseline.read_bytes()
    baseline = json.loads(baseline_bytes)
    config = json.loads(baseline_bytes)
    run_id = "candidate-vllm-draft-fp8-projection-001"
    original = config["command"]
    if original[1] != "serve" or not original[0].endswith("/bin/vllm"):
        raise RuntimeError("Expected the preserved candidate016 vLLM CLI")
    prefix = original[0].removesuffix("/vllm") + "/python"
    config["command"] = [
        prefix, "/workspace/ripple-opt/plugins/draft-fp8-kv-v001/launch.py",
        "--reports-dir", f"/workspace/ripple-opt/runs/{run_id}/projection-gate",
        "--", *original[1:],
    ]
    config["run_id"] = run_id
    config["hypothesis"] = (
        "Source-pinned optional FP8 draft context KV-only projection. Same exact "
        "target, draft PTPC format, serving flags and graph sizes as016. Mandatory "
        "startup eager and projection CUDA-graph numeric gates; no installed "
        "baseline source changes. Trial only if profile017 supports investment."
    )
    for key, suffix in (("VLLM_CACHE_ROOT", "vllm"),
                        ("TORCHINDUCTOR_CACHE_DIR", "inductor")):
        config["env"][key] = (
            "/workspace/ripple-opt/candidate-cache/draft-fp8-kv-v001/" + suffix
        )
    assert config["command"][5:] == baseline["command"][1:]
    changed_env = {key: {"before": baseline["env"][key], "after": value}
                   for key, value in config["env"].items()
                   if baseline["env"].get(key) != value}
    assert set(changed_env) == {"VLLM_CACHE_ROOT", "TORCHINDUCTOR_CACHE_DIR"}
    config_path = root / (run_id + ".json")
    config_path.write_text(json.dumps(config, indent=2) + "\n",
                           encoding="utf-8", newline="\n")
    diff = {
        "baseline_path": str(args.baseline),
        "baseline_sha256": hashlib.sha256(baseline_bytes).hexdigest(),
        "candidate_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
        "serving_arguments_identical": True,
        "command_prefix_changes_only": config["command"][:5],
        "environment_changes": changed_env,
        "unmodified_memory_ceiling_bytes": config["memory_limit_bytes"],
        "status": "CPU_CONFIG_DIFF_ONLY_NOT_DEPLOYED",
    }
    (root / "CONFIG-DIFF.json").write_text(json.dumps(diff, indent=2) + "\n",
                                          encoding="utf-8", newline="\n")
    print(json.dumps({"config": config_path.name, **diff}))


if __name__ == "__main__":
    main()
