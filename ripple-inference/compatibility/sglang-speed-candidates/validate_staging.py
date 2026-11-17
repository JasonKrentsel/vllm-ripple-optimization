"""CPU-only validation of candidate argv, vendor identity, and source byte pins."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import py_compile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def normalize_template(argv):
    argv = list(argv)
    argv[argv.index("--chat-template") + 1] = "PINNED_CHAT_TEMPLATE"
    return argv


def main():
    old = ROOT / "serve_redhat.baseline003.py"
    new = ROOT / "bundle" / "serve_redhat.py"
    assert hashlib.sha256(old.read_bytes()).hexdigest() == "72f2c1cbc6aded3fffebb07fc27300995761f43f1955effa58e0c41241abc3cd"
    original = load_module(old, "sglang_original_003")
    candidate = load_module(new, "sglang_speed_candidates")
    candidate.verify_vendor_files()
    args = argparse.Namespace(
        target=Path("/target"), draft=Path("/draft"), port=31000,
        mem_fraction_static=0.62, draft_tokens=8, draft_kv_cache_dtype="fp8_e4m3",
        max_running_requests=3, chunked_prefill_size=1024, graphs=True,
        no_speculation=False, enable_torch_compile=False, torch_compile_max_bs=2,
        fp4_gemm_backend="flashinfer_cutlass",
    )
    baseline = normalize_template(original.make_argv(args))
    unchanged = normalize_template(candidate.make_argv(args))
    assert unchanged == baseline
    args.enable_torch_compile = True
    compiled = normalize_template(candidate.make_argv(args))
    at = compiled.index("--enable-torch-compile")
    assert compiled[at:at + 3] == ["--enable-torch-compile", "--torch-compile-max-bs", "2"]
    assert compiled[:at] + compiled[at + 3:] == baseline
    args.enable_torch_compile = False
    args.fp4_gemm_backend = "flashinfer_cudnn"
    cudnn = normalize_template(candidate.make_argv(args))
    at = baseline.index("--fp4-gemm-backend") + 1
    assert cudnn[at] == "flashinfer_cudnn"
    cudnn[at] = "flashinfer_cutlass"
    assert cudnn == baseline
    py_compile.compile(str(new), doraise=True)
    report = {
        "status": "passed", "scope": "CPU only; no SGLang/Torch imports or GPU execution",
        "checks": [
            "original003 wrapper byte hash matches archived inputs",
            "all pinned vendor file hashes match",
            "default argv exactly matches003 except equivalent pinned-template directory",
            "compile variant adds only enable-torch-compile and max-bs2",
            "cuDNN variant changes only fp4-gemm-backend value",
            "candidate wrapper py_compile passes",
        ],
        "candidate_wrapper_sha256": hashlib.sha256(new.read_bytes()).hexdigest(),
        "runtime_validated": False,
    }
    (ROOT / "local-validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
