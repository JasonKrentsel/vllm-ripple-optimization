"""Derive a cuDNN NVFP4-only trial from the immutable016 configuration."""

import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    baseline_bytes = args.baseline.read_bytes()
    expected_sha = (
        "49a1f5cb708384b054c6ecd8bb050466b801102966f67e4ed957490617332e6e"
    )
    if hashlib.sha256(baseline_bytes).hexdigest() != expected_sha:
        raise RuntimeError("Expected immutable 016 baseline bytes")
    baseline = json.loads(baseline_bytes)
    candidate = json.loads(baseline_bytes)
    if "--kernel-config" in baseline["command"]:
        raise RuntimeError("Unexpected baseline override; review before combining")
    override = {"linear_backend_per_quant": {"nvfp4_w4a4": "flashinfer_cudnn"}}
    candidate["command"].extend(["--kernel-config", json.dumps(override)])
    candidate["run_id"] = "candidate-vllm-cudnn-nvfp4-022"
    candidate["hypothesis"] = (
        "NVFP4-only FlashInfer cuDNN backend, all016 serving parameters unchanged. "
        "Source-eligible SM120; preserves target checkpoint format and both FP8 "
        "projection paths. Unverified cuDNN plan/numerics/graph/memory behavior."
    )
    cache_root = "/workspace/ripple-opt/candidate-cache/cudnn-nvfp4-022/"
    for key, suffix in (
        ("VLLM_CACHE_ROOT", "vllm"),
        ("TORCHINDUCTOR_CACHE_DIR", "inductor"),
        ("VLLM_FLASHINFER_AUTOTUNE_CACHE_DIR", "autotune"),
        ("FLASHINFER_AUTOTUNE_CACHE_DIR", "autotune"),
    ):
        candidate["env"][key] = cache_root + suffix
    assert candidate["command"][:-2] == baseline["command"]
    assert candidate["memory_limit_bytes"] == 70000000000
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / (candidate["run_id"] + ".json")
    path.write_text(json.dumps(candidate, indent=2) + "\n",
                    encoding="utf-8", newline="\n")
    diff = {
        "baseline_sha256": hashlib.sha256(baseline_bytes).hexdigest(),
        "candidate_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "added_serving_argv": candidate["command"][-2:],
        "other_serving_argv_identical": True,
        "env_changes": {key: {"before": baseline["env"].get(key), "after": value}
                        for key, value in candidate["env"].items()
                        if baseline["env"].get(key) != value},
        "status": "SOURCE_SUPPORTED_NOT_RUNTIME_VALIDATED",
    }
    (args.output_dir / "launch-diff.json").write_text(
        json.dumps(diff, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(diff, indent=2))


if __name__ == "__main__":
    main()
