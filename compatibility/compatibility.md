# Ripple exact-configuration compatibility audit

Audit date: November16,2026. Scope: source inspection only; no GPU runs, server changes, or performance measurements by this agent. The primary agent subsequently clarified that the old throwaway vLLM instance can be ignored and a new pinned nightly should become the preserved baseline.

**Decision: prioritize the pinned vLLM nightly, and retain SGLang for one bounded smoke test. There is no justified source-only exclusion of SGLang yet.** Its BF16 server adapter is incompatible, but the author also publishes a separate quantization-aware adapter. That implementation appears able to load the exact RedHat mixed compressed-tensors checkpoint with standard SGLang layers. A minimal launcher is staged in `sglang-candidate/`; it is not a runtime pass.

## Pins and scope

| Component | Selected pin | Evidence |
|---|---|---|
| Target | RedHatAI/Ripple-65B-Preview-NVFP4 `b23d6f294102d2266a77f166bd0a35574579810b` | [config](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/config.json), [weight index](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/model.safetensors.index.json) |
| Draft | ricursiveAI/Ripple-65B-Preview-DFlash2 `35609b3be3dd08a822b3ba1257c1ea5dd6f87632` | [config](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-DFlash2/blob/35609b3be3dd08a822b3ba1257c1ea5dd6f87632/config.json) |
| vLLM candidate | cu132 nightly `0.34.0rc1.dev643`, commit `2deea9af98f5d26334fa98cde44df2db4a09ba72` | Version/index selection supplied by primary; source checked at this commit. [common dependencies](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/requirements/common.txt), [CUDA dependencies](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/requirements/cuda.txt) |
| SGLang candidate | `0.5.19`, tag resolves to `0bcd822377da7b5718e674eaf9c870d349424dd1` | [package requirements](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/pyproject.toml) |
| SGLang Ripple adapter | Original author's NVFP4 repo, code revision `6a2221d3a54e5b364249b7eeccc1d98807666c09` | [model implementation](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-NVFP4/blob/6a2221d3a54e5b364249b7eeccc1d98807666c09/inference/local/model.py), [parser](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-NVFP4/blob/6a2221d3a54e5b364249b7eeccc1d98807666c09/inference/local/ripple_format.py), [vendor requirements](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-NVFP4/blob/6a2221d3a54e5b364249b7eeccc1d98807666c09/inference/local/requirements.txt) |

The adapter code's repository does not select target weights. The target remains the smaller RedHat checkpoint, with attention FP8W8A8 and MLP NVFP4W4A4. Substituting the author's larger ModelOpt checkpoint would violate the goal.

## Exact requirement matrix

All cells below are **source-supported or unverified**, never runtime-passed.

| Requirement | vLLM pinned nightly | SGLang0.5.19 + vendor quantization-aware plugin | Acceptance gate |
|---|---|---|---|
| Ripple architecture | Native `RicursiveForCausalLM`, quantized projections, value residual, gated attention, local RoPE/global NoPE | Vendor model passes quantization config to Q/K/V/O/gate and merged MLP; preserves Ripple architecture | Load exact target, reject unmapped/missing weights, coherent completions |
| Exact RedHat format | CT dispatch supports group-specific FP8 and NVFP4 schemes | CT0.5.19 reader supports per-group mixed format; expected index keys match registered parameters | CPU config parsing first; successful load with correct layer methods and dtypes |
| FP8 target KV | `fp8_e4m3` supported independently of draft KV | `--kv-cache-dtype fp8_e4m3` plus separate draft override exists | Inspect actual pool dtype, per-layer scale source, backend, and long-context quality |
| Matching DFlash2 | Native Ripple draft dispatch when `DFlash2DraftModel` has NoPE layers | Vendor import patch adds NoPE, strict draft load, short-block convolution fix, and reserve checks | Correct draft weights; nonzero actual proposals and acceptances; correctness against target-only |
| JSON-schema with speculation | Grammar manager masks speculative positions; scheduler preserves slots and handles grammar rejection | DFlash verifier constructs and applies chain-position grammar masks | Strict JSON validation with nonzero speculation metrics; nested schemas and reasoning transition |
| Tools and streaming | Native Ripple unified parser and registered reasoning/tool adapters | Vendor `ripple_format` handles streaming deltas, multi-call chunks, and Hermes-style structural tags | Reconstruct streamed arguments, validate tools, execute local tool, feed result back, final answer |
| 131072 total tokens/request | Target/draft configs and engine controls accommodate this length by source | Context131072 plus compact draft window16384; target stays long-context | Two distinct near-limit prompts with generation reserve, both actively decoding |
| Two concurrent contexts below70e9 bytes | Unverified | Unverified | Actual whole-GPU startup/steady/peak measurements; no queued-only or prefix-sharing shortcut |
| Speculation accelerates real workloads | Unverified | Unverified | Matched target-only vs speculative task latency, success, TTFT, decode, draft metrics |

### vLLM evidence and proposed configuration

The [native target](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/ricursive.py) receives quantization configuration in attention and MLP projections. The [draft configuration](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/speculative.py#L854) recognizes Ripple's NoPE draft and dispatches its dedicated [draft implementation](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/model_executor/models/ricursive_dflash2.py). The existing official recipe is a useful launch pattern, not proof of RedHat-on-SM120 performance: its hardware tests and original quantized checkpoint differ.

Proposed core flags, subject to installed CLI validation:

```text
--max-model-len 131072
--max-num-seqs 2
--kv-cache-dtype fp8_e4m3
--reasoning-parser ripple
--tool-call-parser ripple
--enable-auto-tool-choice
--speculative-config '{"method":"dflash","model":"LOCAL_PINNED_DRAFT","num_speculative_tokens":8,"kv_cache_dtype":"bfloat16"}'
```

Record explicit target revision/tokenizer and draft revision. Start with a supported automatically selected attention backend or an installed-help-verified SM120 backend. DFlash requires non-causal draft attention, so target and draft backends need not be identical. Do not force B200/SM100-only TRTLLM or CuTeW4A4 kernels onto SM120. Do not select W4A16 as an unnoticed substitute for the requested W4A4 target format.

`SpeculativeConfig.max_model_len` is a speculation cutoff, not a compact draft-window knob. Setting it to16384 risks turning speculation off for long requests. The downloaded draft already has max_position_embeddings131072, four sliding4096 layers, and one global NoPE layer. Keep its architectural semantics unless a supported window mechanism is explicitly evaluated. [Draft configuration source](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/speculative.py#L556)

The [grammar manager](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/structured_output/__init__.py#L398) allocates a mask per speculative position and rolls back tentative grammar state. The [scheduler](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/sched/scheduler.py#L2966) retains grammar-aware speculative handling. This supports testing the combination; it does not guarantee every JSON-schema construct or streaming/tool case. The [Ripple parser](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/parser/ripple.py) covers reasoning and tool syntax; test argument assembly across speculative multi-token chunks.

Dependency risk: selected vLLM pins compressed-tensors0.20.1; RH records exporter0.20.2.a20261102. The checkpoint uses recognized field families, so the version difference alone is not a rejection. Test `CompressedTensorsConfig.from_config` in the actual installed environment before loading weights; save parsed schemes. CUDA source pins torch2.14.0 and FlashInfer0.7.4. The installed wheel manifest, rather than this source file alone, determines runtime dependencies.

Memory control: [CacheConfig](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/config/cache.py#L388) states that explicit `kv_cache_memory_bytes` overrides `gpu_memory_utilization`. A utilization ratio is not a hard total-memory cap. Include CUDA graph pools, temporary activations, draft weights/KV, and driver/runtime memory in NVML measurements. New extensible KV allocation can change when pages are physically committed; startup-only inspection is insufficient.

### SGLang: why the initial exclusion would have been premature

The [base BF16 server adapter](https://huggingface.co/ricursiveAI/Ripple-65B-Preview/blob/b172323ffd63e62de9ce1ba3830dfffe493c7671/inference/server/model.py) rejects quantization, and its launcher requires BF16 KV. That is one supported author path, not the entire SGLang ecosystem.

The separate NVFP4 `inference/local/model.py` accepts `quant_config` and uses existing SGLang quantized linear implementations. RH's layer keys match those registrations: attention `.weight` + `.weight_scale`, and MLP `.weight_packed`, `.weight_scale`, `.weight_global_scale`, `.input_global_scale`. Its gate/up loader maps both into `gate_up_proj` with shard IDs. Broad regex groups `self_attn.*` and `mlp.*` match the implementation's names. SGLang0.5.19 explicitly carries each group's format instead of assuming the top-level mixed-precision marker is a concrete scheme. [CT parser](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/quantization/compressed_tensors/compressed_tensors.py), [NVFP4 parameter registration](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/quantization/compressed_tensors/schemes/compressed_tensors_w4a4_nvfp4.py), [FP8 registration](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/quantization/compressed_tensors/schemes/compressed_tensors_w8a8_fp8.py)

SGLang0.5.19 exposes `--speculative-draft-kv-cache-dtype bfloat16`; it need not inherit targetFP8. Its DFlash verifier applies grammar masks to the proposal chain. Its compact draft window bounds the drafter's recent target KV and leaves the target verifier context unchanged. [Flags](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/server_args.py#L2194), [DFlash grammar verification](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/speculative/dflash_worker_v2.py#L2102)

Important restrictions in the staged launcher:

- Keep `ripple_spark_kernels=stock`: the author's fused Spark MLP accesses ModelOpt-specific fields that CT does not provide.
- Use FlashInfer attention and `flashinfer_cutlass` FP4 GEMM for SM120, rather than the BF16 server launcher's SM100-oriented TRTLLM backend.
- Avoid the author's `spark.run_worker` KV reset; it explicitly assumes BF16 KV. The replacement keeps only its documented PDL-softmax workaround.
- The author model silently skips unmatched target keys. The wrapper adds load-name coverage checks so an apparent load cannot conceal skipped weights.
- Use an isolated environment. SGLang0.5.19 pins compressed-tensors0.18.0, an additional schema risk requiring CPU parse verification before GPU load. Do not upgrade dependencies silently to make imports pass.

These are launch/configuration adaptations and diagnostic assertions, not newly implemented quantization kernels or model layers. If the smoke reveals that actual model-support changes are necessary, drop SGLang per the goal. A backend selection fix or ordinary version/configuration correction may still fit the bounded smoke budget.

### Public recipes are useful leads, not our benchmark

[PureTensor's pinned recipe](https://github.com/puretensor/Ripple-65B-Preview-1x-RTX-PRO-6000/blob/789840c263d5d5d66100b21733fdf27598942a5d/README.md) demonstrates a related SGLang NVFP4+DFlash2 path on one RTXPRO6000. It uses the larger original ModelOpt checkpoint, BF16 KV, roughly85GBfree, and batch1; its code/reasoning speeds are not estimates for our constrained deployment. Its stated quality checks also do not establish our NVFP4+FP8KV tuple.

[Bertholomus's FP8-attention recipe](https://huggingface.co/bertholomus/Ripple-65B-Preview-NVFP4-FP8Attn/blob/167e535597455e668f02b7acda934658f520a89d/recipe/serve.py) uses another mixed ModelOpt export and keeps BF16 KV. It is useful evidence that the vendor quantization-aware adapter handles FP8 attention on SM120. It neither validates the RedHat compressed-tensors representation nor our FP8 KV requirement.

## Minimal runtime gate and measurements

1. Record actual packages, image/CUDA/driver, SM, configs, tokenizer/template, revision identity, flags, and file hashes. Parse CT configuration and import parsers/model registry before GPU load.
2. Run target-only short deterministic completion under the total-memory watchdog. Confirm target layer quantization methods and real FP8 KV dtype/scales. RH has no calibrated KV scheme; a default unit scale is a test condition, not calibrated quality evidence.
3. Add the pinned draft and verify it loads fully, preserves NoPE, uses intended dtype, and produces real proposal/acceptance counters. Compare task correctness and latency to target-only.
4. Test strict JSON schema, streaming tool arguments including multiple calls in one chunk, real local tool execution plus response round trip, and multi-turn reasoning. Test relevant combinations with speculation on; do not infer them from separate tests.
5. Prove two distinct near-limit contexts are simultaneously active, each with prompt+reserved output≤131072. Record individual stream timestamps, scheduler activity, completion, preemptions, and peak total GPU memory. Context flags and queue acceptance alone are not proof.
6. Only then compare speed. Preserve raw request/response and Prometheus deltas. Separate proposed, grammar-valid/verified, accepted, emitted, and final useful output tokens. Streaming chunks are not tokens. Report successful task latency and quality alongside decode rates.

Stop the SGLang path if this requires a quantized Ripple model port, breaks required API features, or cannot meet actual capacity/memory after straightforward configuration. Neither framework has passed this gate as a result of this source audit.

## Source snapshots

`evidence/` contains the fetched public source excerpts/full source files and metadata used here, including the original upstream scan at `045c9fbb...`, the selected SGLang release files, and selected vLLM nightly files. `sglang-candidate/source-manifest.json` records hashes and exact origin URLs of staged executable vendor files. Older `work/research/` snapshots remain useful context but must not override the newly selected vLLM commit.
