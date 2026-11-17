"""Reproduce this candidate from frozen003 bytes. CPU stdlib only."""
import ast
import hashlib
import json
from pathlib import Path, PurePosixPath
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[3]
BASE = WORKSPACE / "outputs/compatibility/sglang-profile-001/baseline-bundle"
BASE_CONFIG = WORKSPACE / "outputs/ripple-inference/results/baseline-sglang-dflash-fp8kv-003/config.json"
EXPECTED_WRAPPER = "72f2c1cbc6aded3fffebb07fc27300995761f43f1955effa58e0c41241abc3cd"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save_exact(path, data):
    if path.exists() and path.read_bytes() != data:
        raise RuntimeError(f"Refusing to overwrite different candidate bytes: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(data)


def json_bytes(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def resolve_argv(data, args):
    tree = ast.parse(data.decode())
    function = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                    and n.name == "make_argv")
    # Execute only the pure argument-builder; no module imports, checkpoints,
    # credentials, SGLang, Torch, networking, or CUDA initialization.
    module = ast.Module(body=[function], type_ignores=[])
    ns = {"ROOT": PurePosixPath("/normalized-identical-bundle")}
    exec(compile(module, "<make_argv only>", "exec"), ns)
    return ns["make_argv"](args)


def main():
    original = (BASE / "serve_redhat.py").read_bytes()
    assert sha(original) == EXPECTED_WRAPPER
    needle = b'"--speculative-draft-model-quantization", "unquant"'
    replacement = b'"--speculative-draft-model-quantization", "w8a8_fp8"'
    assert original.count(needle) == 1
    candidate = original.replace(needle, replacement)
    compile(candidate, "serve_redhat.py", "exec")
    save_exact(HERE / "bundle/serve_redhat.py", candidate)

    manifest = json.loads((BASE / "source-manifest.json").read_bytes())
    for item in manifest["vendor_files"]:
        data = (BASE / item["file"]).read_bytes()
        assert sha(data) == item["sha256"]
        save_exact(HERE / "bundle" / item["file"], data)
    save_exact(HERE / "bundle/source-manifest.json", (BASE / "source-manifest.json").read_bytes())

    baseline = json.loads(BASE_CONFIG.read_bytes())
    cfg = json.loads(BASE_CONFIG.read_bytes())
    cfg["run_id"] = "candidate-sglang-draft-fp8-001"
    cfg["hypothesis"] = "Only draft weight quantization changes from valid003: online w8a8_fp8 for supported draft linears. Target RedHat compressed-tensors mixed FP8/NVFP4 and draft FP8 KV remain unchanged. No torch.compile addition. Runtime unverified."
    cfg["command"][1] = "/workspace/ripple-opt/sglang-draft-fp8-001/bundle/serve_redhat.py"
    cfg["expected_quantization"] = {
        "target": "compressed-tensors",
        "target_format": "mixed-precision",
        "target_group_formats": ["float-quantized", "nvfp4-pack-quantized"],
        "target_kv": "fp8_e4m3",
        "draft_linear_weights": "w8a8_fp8 (online)",
        "draft_kv": "fp8_e4m3",
        "runtime_validated": False,
    }
    save_exact(HERE / "candidate-sglang-draft-fp8-001.json", json_bytes(cfg))

    args = SimpleNamespace(
        target=PurePosixPath("/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4"),
        draft=PurePosixPath("/workspace/models/ricursiveAI/Ripple-65B-Preview-DFlash2"),
        port=31000, max_running_requests=3, chunked_prefill_size=1024,
        mem_fraction_static=0.62, graphs=True, no_speculation=False,
        draft_kv_cache_dtype="fp8_e4m3", draft_tokens=8,
    )
    old = resolve_argv(original, args)
    new = resolve_argv(candidate, args)
    assert len(old) == len(new)
    diff = [{"index":i,"flag":old[i-1],"before":a,"after":b}
            for i,(a,b) in enumerate(zip(old,new)) if a != b]
    assert len(diff) == 1 and diff[0]["flag"] == "--speculative-draft-model-quantization"
    assert diff[0]["before"] == "unquant" and diff[0]["after"] == "w8a8_fp8"
    assert cfg["command"][0] == baseline["command"][0]
    assert cfg["command"][2:] == baseline["command"][2:]
    assert cfg["memory_limit_bytes"] == 70000000000
    assert new[new.index("--speculative-draft-kv-cache-dtype")+1] == "fp8_e4m3"
    assert "--enable-torch-compile" not in new
    # Target format and secret-handling functions remain byte-equivalent.
    assert candidate.replace(replacement, needle) == original
    report = {
        "all_checks_passed": True,
        "baseline_wrapper_sha256": sha(original),
        "candidate_wrapper_sha256": sha(candidate),
        "baseline_config_sha256": sha(BASE_CONFIG.read_bytes()),
        "candidate_config_sha256": sha(json_bytes(cfg)),
        "vendor_files_unchanged": True,
        "wrapper_source_change_count": 1,
        "resolved_argv_differences_after_normalizing_bundle_location": diff,
        "config_command_differences": "Only wrapper staging path; argv flags unchanged",
        "target_CT_enforced_by_unchanged_checkpoint_preflight": True,
        "target_CT_runtime_flag": "Unchanged auto-detection from exact checkpoint; no new target flag",
        "api_key_handling_unchanged": True,
        "torch_compile_not_added": True,
        "baseline_resolved_argv": old,
        "candidate_resolved_argv": new,
        "torch_or_sglang_imported": False,
        "gpu_executed": False,
        "runtime_validated": False,
    }
    save_exact(HERE / "local-validation.json", json_bytes(report))
    print(json.dumps({k:report[k] for k in ("all_checks_passed", "candidate_wrapper_sha256",
        "candidate_config_sha256", "resolved_argv_differences_after_normalizing_bundle_location")}))


if __name__ == "__main__":
    main()

