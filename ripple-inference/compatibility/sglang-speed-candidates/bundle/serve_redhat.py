#!/usr/bin/env python3
"""Isolated, source-audited candidate. NOT a runtime-validated deployment.

Uses Ricursive's unmodified quantization-aware adapter; never imports spark.py.
Only the primary agent may run this against the shared GPU.
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_private_api_key():
    """Consume launch-only secrets; never place them in argv or diagnostic JSON."""
    own_key = os.environ.pop("SGLANG_API_KEY", None)
    baseline_key = os.environ.pop("VLLM_API_KEY", None)
    key = own_key or baseline_key
    if not key:
        raise RuntimeError("Set SGLANG_API_KEY or VLLM_API_KEY in the private launch environment")
    if not key.isascii() or "\r" in key or "\n" in key:
        raise ValueError("API key must be ASCII without line breaks")
    return key


def redact_server_args_readbacks(args_class):
    """SGLang logs resolved_dict and exposes it via server_info; redact there only."""
    original = args_class.resolved_dict
    if getattr(original, "_ripple_secret_redacted", False):
        return

    @functools.wraps(original)
    def redacted(self):
        result = dict(original(self))
        for name in ("api_key", "admin_api_key"):
            if result.get(name) is not None:
                result[name] = "[REDACTED]"
        return result

    redacted._ripple_secret_redacted = True
    args_class.resolved_dict = redacted


def verify_vendor_files():
    manifest = json.loads((ROOT / "source-manifest.json").read_text())
    for item in manifest["vendor_files"]:
        actual = hashlib.sha256((ROOT / item["file"]).read_bytes()).hexdigest()
        if actual != item["sha256"]:
            raise RuntimeError(f"Pinned vendor file changed: {item['file']}")


def register_adapter():
    verify_vendor_files()
    from sglang.srt.models.registry import ModelRegistry
    from sglang.srt.server_args import ServerArgs
    from model import RicursiveForCausalLM
    import ripple_format
    redact_server_args_readbacks(ServerArgs)
    original_load = RicursiveForCausalLM.load_weights
    if not getattr(original_load, "_ripple_target_checked", False):
        @functools.wraps(original_load)
        def checked_load(self, weights):
            parameter_names = set(dict(self.named_parameters(remove_duplicate=False)))
            seen, unexpected = set(), []

            def checked_weights():
                for name, weight in weights:
                    mapped = name.replace(".gate_proj.", ".gate_up_proj.").replace(".up_proj.", ".gate_up_proj.")
                    if "rotary_emb.inv_freq" not in mapped:
                        if mapped not in parameter_names:
                            unexpected.append(name)
                        else:
                            seen.add(mapped)
                    yield name, weight

            result = original_load(self, checked_weights())
            # Runtime KV scales are allowed to have no checkpoint value.
            missing = {name for name in parameter_names - seen if not name.endswith(("k_scale", "v_scale"))}
            if unexpected or missing:
                raise ValueError(f"Target load coverage failed: unused={unexpected[:20]}, missing={sorted(missing)[:20]}")
            print(json.dumps({"target_load_coverage": "passed", "parameter_names": len(parameter_names),
                              "loaded_parameter_names": len(seen)}), flush=True)
            return result

        checked_load._ripple_target_checked = True
        RicursiveForCausalLM.load_weights = checked_load
    ModelRegistry.models["RicursiveForCausalLM"] = RicursiveForCausalLM
    ripple_format.register()


def run_worker(server_args, *args, **kwargs):
    """Keep the vendor's PDL workaround without its BF16-only KV-scale reset."""
    register_adapter()
    from sglang.kernels.ops.speculative.dspark import dspark_accept
    from sglang.srt.managers.scheduler import run_scheduler_process
    softmax = dspark_accept._flashinfer_softmax

    @functools.wraps(softmax)
    def safe_softmax(*a, **kw):
        kw["enable_pdl"] = False
        return softmax(*a, **kw)

    dspark_accept._flashinfer_softmax = safe_softmax
    return run_scheduler_process(server_args, *args, **kwargs)


def check_checkpoints(target: Path, draft: Path | None):
    cfg = json.loads((target / "config.json").read_text())
    q = cfg.get("quantization_config", {})
    if cfg.get("architectures") != ["RicursiveForCausalLM"]:
        raise ValueError("Expected the Red Hat Ripple architecture")
    if q.get("quant_method") != "compressed-tensors" or q.get("format") != "mixed-precision":
        raise ValueError("Expected exact Red Hat mixed compressed-tensors format")
    groups = q.get("config_groups", {})
    formats = {group.get("format") for group in groups.values()}
    if formats != {"float-quantized", "nvfp4-pack-quantized"}:
        raise ValueError("Expected FP8 attention + NVFP4 MLP groups")
    if cfg.get("num_hidden_layers") != 80 or cfg.get("sliding_window") != 1024:
        raise ValueError("Unexpected target architecture parameters")
    if draft is not None:
        d = json.loads((draft / "config.json").read_text())
        if d.get("architectures") != ["DFlash2DraftModel"] or d.get("quantization_config"):
            raise ValueError("Expected matching unquantized DFlash2 draft")
        if d.get("no_rope_layers") != [4]:
            raise ValueError("Expected Ripple DFlash2 NoPE layer")
    # Revision identity must also be proven by the primary's download manifest.
    print(json.dumps({"checkpoint_format_preflight": "passed", "target_kv_scales_in_config": q.get("kv_cache_scheme"),
                      "warning": "Shape/format check does not verify weight content or runtime correctness"}), flush=True)


def make_argv(a):
    argv = [
        "--model-path", str(a.target), "--served-model-name", "ripple-redhat-sglang-candidate",
        "--chat-template", str(ROOT / "chat_template.jinja"),
        "--host", "127.0.0.1", "--port", str(a.port), "--trust-remote-code",
        "--dtype", "bfloat16", "--kv-cache-dtype", "fp8_e4m3", "--tp-size", "1",
        "--attention-backend", "flashinfer", "--fp4-gemm-backend", a.fp4_gemm_backend,
        "--flashinfer-autotune-skip-ops", "fp8_gemm",
        "--context-length", "131072", "--max-total-tokens", "262400",
        "--max-running-requests", str(a.max_running_requests), "--chunked-prefill-size", str(a.chunked_prefill_size),
        "--mem-fraction-static", str(a.mem_fraction_static),
        "--cuda-graph-backend-prefill", "disabled",
        "--cuda-graph-backend-decode", "full" if a.graphs else "disabled",
        "--disable-radix-cache", "--model-loader-extra-config", '{"enable_multithread_load":false}',
        "--json-model-override-args", '{"ripple_spark_kernels":"stock"}',
        "--grammar-backend", "xgrammar", "--reasoning-parser", "ripple", "--tool-call-parser", "ripple",
        "--enable-metrics", "--random-seed", "0", "--watchdog-timeout", "1800",
    ]
    if a.graphs:
        argv += ["--cuda-graph-bs-decode", "1", "2"]
    if a.enable_torch_compile:
        argv += ["--enable-torch-compile", "--torch-compile-max-bs", str(a.torch_compile_max_bs)]
    if not a.no_speculation:
        argv += [
            "--speculative-draft-model-path", str(a.draft), "--speculative-algorithm", "DFLASH",
            "--speculative-draft-model-quantization", "unquant",
            "--speculative-draft-kv-cache-dtype", a.draft_kv_cache_dtype,
            "--speculative-num-draft-tokens", str(a.draft_tokens),
            "--speculative-draft-window-size", "16384", "--speculative-draft-attention-backend", "triton",
        ]
    return argv


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target", type=Path, required=True)
    p.add_argument("--draft", type=Path)
    p.add_argument("--port", type=int, default=31000)
    p.add_argument("--mem-fraction-static", type=float, default=0.62)
    p.add_argument("--draft-tokens", type=int, default=8)
    p.add_argument("--draft-kv-cache-dtype", choices=["bfloat16", "fp8_e4m3"], default="bfloat16")
    p.add_argument("--max-running-requests", type=int, default=2)
    p.add_argument("--chunked-prefill-size", type=int, default=2048)
    p.add_argument("--no-speculation", action="store_true")
    p.add_argument("--graphs", action="store_true")
    p.add_argument("--enable-torch-compile", action="store_true")
    p.add_argument("--torch-compile-max-bs", type=int, default=2)
    p.add_argument("--fp4-gemm-backend", choices=["flashinfer_cutlass", "flashinfer_cudnn"], default="flashinfer_cutlass")
    p.add_argument("--print-args", action="store_true")
    a = p.parse_args()
    if a.enable_torch_compile and (not a.graphs or a.torch_compile_max_bs < 1):
        p.error("The compile trial requires --graphs and a positive compile batch limit")
    if not a.no_speculation and a.draft is None:
        p.error("--draft is required unless --no-speculation")
    if not 0 < a.mem_fraction_static < 0.70:
        p.error("Use a static allocation fraction below 0.70 and an external total-memory guard")
    check_checkpoints(a.target, None if a.no_speculation else a.draft)
    verify_vendor_files()
    argv = make_argv(a)
    print(json.dumps({"sglang_argv": argv, "runtime_validated": False,
                      "memory_warning": "Static fraction is NOT a total-memory ceiling. External NVML guard required."}), flush=True)
    if a.print_args:
        return
    api_key = read_private_api_key()
    os.environ.setdefault("SGLANG_FLASHINFER_USE_PAGED", "1")
    os.environ.setdefault("FLASHINFER_USE_CUDA_NORM", "1")
    register_adapter()
    from sglang.srt.entrypoints.http_server import launch_server
    from sglang.srt.server_args import prepare_server_args
    server_args = prepare_server_args(argv)
    # prepare_server_args returns an unresolved record in pinned SGLang0.5.19.
    # Set auth before launch's resolve_once; actual fields remain unredacted.
    server_args.api_key = api_key
    launch_server(server_args, run_scheduler_process_func=run_worker)


# SGLang spawns tokenizer/server processes: parser registration must survive spawn.
if __name__ == "__mp_main__":
    register_adapter()
if __name__ == "__main__":
    main()
