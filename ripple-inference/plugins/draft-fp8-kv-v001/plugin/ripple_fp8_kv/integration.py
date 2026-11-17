"""Post-load integration for the exact pinned Ripple class only."""

import functools
import json
import logging
import os
from pathlib import Path

from .pins import verify_sources

_REGISTERED = False
_LOG = logging.getLogger(__name__)


def _require(condition, message):
    if not condition:
        raise RuntimeError("FP8 KV-only integration refused: " + message)


def _guard_config(config):
    """Bound the first experiment; unsupported modes fail before model load."""
    from vllm import envs

    spec = config.speculative_config
    _require(spec is not None and spec.method == "dflash", "not DFlash")
    _require(spec.num_speculative_tokens == 7, "only verify width 8 audited")
    _require(not spec.prefill_context_kv_only, "context-only pruning unaudited")
    _require(config.lora_config is None, "LoRA unsupported by experiment")
    _require(config.weight_transfer_config is None, "weight transfer/reload forbidden")
    _require(config.kv_transfer_config is None, "disaggregated cache unaudited")
    parallel = config.parallel_config
    _require(parallel.tensor_parallel_size == 1, "TP must be 1")
    _require(parallel.pipeline_parallel_size == 1, "PP must be 1")
    _require(parallel.data_parallel_size == 1, "DP must be 1")
    _require(config.offload_config.uva.cpu_offload_gb == 0, "UVA offload")
    _require(config.offload_config.prefetch.offload_group_size == 0, "prefetch offload")
    _require(not config.model_config.enable_sleep_mode, "sleep mode/reload")
    _require(not spec.draft_model_config.enable_sleep_mode, "draft sleep mode")
    _require(not envs.VLLM_BATCH_INVARIANT, "batch-invariant mode unaudited")
    _require(envs.VLLM_RELOAD_MODE != "direct", "direct reload forbidden")
    _require(config.scheduler_config.max_num_seqs == 2, "first experiment uses C2")
    rows = config.scheduler_config.max_num_batched_tokens
    _require(16 <= rows <= 2048, "startup gate bounded to 16..2048 prefill rows")
    return rows


def register_impl():
    """Patch only the draft class; imported entry point itself is stdlib-only."""
    global _REGISTERED
    if _REGISTERED:
        return
    _require(os.environ.get("RIPPLE_FP8_KV_OPT_IN") == "v001", "missing opt-in")
    pins = verify_sources()
    report_dir = Path(os.environ["RIPPLE_FP8_KV_REPORT_DIR"])
    _require(report_dir.is_dir(), "report directory absent")
    from vllm.model_executor.models.ricursive_dflash2 import (
        RicursiveDFlash2ForCausalLM,
    )

    cls = RicursiveDFlash2ForCausalLM
    original_init = cls.__init__
    original_postload = cls.process_weights_after_loading
    original_load = cls.load_weights

    @functools.wraps(original_init)
    def guarded_init(self, *, vllm_config, prefix=""):
        rows = _guard_config(vllm_config)
        original_init(self, vllm_config=vllm_config, prefix=prefix)
        self._ripple_fp8_kv_max_rows = rows
        self._ripple_fp8_kv_installed = False

    @functools.wraps(original_load)
    def guarded_load(self, *args, **kwargs):
        _require(not self._ripple_fp8_kv_installed, "weight reload forbidden")
        return original_load(self, *args, **kwargs)

    @functools.wraps(original_postload)
    def postload(self):
        _require(not self._ripple_fp8_kv_installed, "repeated post-load forbidden")
        original_postload(self)
        from .projection import build_projection
        from .validation import validate_projection

        report = {"candidate": "draft-fp8-integration-v001", "pins": pins,
                  "pid": os.getpid(), "passed": False}
        try:
            projection = build_projection(self.model)
            report["validation"] = validate_projection(
                self.model, projection, self._ripple_fp8_kv_max_rows
            )
            report["derived_bytes"] = sum(
                b.numel() * b.element_size() for b in projection.buffers()
            )
            _require(report["derived_bytes"] == 52469760, "derived byte count")
            self.model._context_kv_proj = projection
            self._ripple_fp8_kv_installed = True
            report["passed"] = True
        except Exception as error:
            report["failure"] = f"{type(error).__name__}: {error}"
            raise
        finally:
            path = report_dir / f"projection-worker-{os.getpid()}.json"
            with path.open("x", encoding="utf-8") as output:
                json.dump(report, output, indent=2, allow_nan=False)
                output.write("\n")
        _LOG.warning("RIPPLE_FP8_KV_V001_INSTALLED: gate passed; bytes=%d",
                     report["derived_bytes"])

    cls.__init__ = guarded_init
    cls.load_weights = guarded_load
    cls.process_weights_after_loading = postload
    _REGISTERED = True
    _LOG.warning("RIPPLE_FP8_KV_V001_REGISTERED: source hashes verified")
