# SGLang004 XQA: rejected runtime candidate

The candidate changed target decode/verification to `trtllm_mha`, page size to64, and `SGLANG_RAGGED_VERIFY_MODE` to`static`, retaining FlashInfer prefill, Triton FP8 draft KV, graph execution and the same checkpoint bytes. It passed only1/4 smoke checks and was stopped before capacity/performance testing. Peak sampled whole-device usage was68,669,145,088 bytes (68.669GB;65,488MiB). Lower memory does not compensate for the failed qualification.

Locally archived response evidence:

| Probe | Observation | Classification |
|---|---|---|
| Plain | `READY`,2 completion tokens, normal stop | Passed minimal transport/generation |
| Nested JSON |38 completion tokens; valid JSON; first item name `":"` instead of requested value | Semantic answer failure; not proof of grammar violation |
| Conflicting-instruction schema |2048 completion tokens; `finish_reason:length`; long whitespace/repetition; incomplete JSON | Completion/quality failure; no valid completed schema answer |
| Tool call |960 completion tokens; garbled content; normal stop; zero tool calls | Required tool behavior failed |

The supervisor's `-9` exit followed the deliberate stop. There is no new two128K capacity result or speed qualification for this candidate. SGLang003's previously passing results remain unchanged.

## Bounded source audit

Pinned source: SGLang0.5.19, commit`0bcd822377da7b5718e674eaf9c870d349424dd1`; installed FlashInfer0.6.18. Source snapshots are saved under `outputs/compatibility/evidence/` and hashed in the runtime evidence manifest.

* The [TRTLLM MHA backend header](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/attention/trtllm_mha_backend.py#L3) explicitly describes SM90/SM120 XQA decode, SM90/SM120 NHD paged-KV prefill, and sliding-window support. The selected backend name alone is therefore not an SM100-only mismatch.
* The backend has a full-to-SWA page mapping, per-layer SWA page-table selection, and passes each layer's sliding window into decode/verification. The shared tensor-layout and page-table paths remain numerical-debugging candidates, but their presence means it would be inaccurate to assert that SWA is simply unsupported.
* Its [FP8 scale helpers](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/layers/attention/trtllm_mha_backend.py#L427) compute QK and PV descales from scalar layer scales. A tensor-only scale fallback warns and substitutes1.0. No `Ignoring tensor ... scale` warning was found in the inspected runtime log. This absence does not prove that every scale value is numerically correct; it also provides no evidence that this fallback caused the regression.
* The pinned vendor Ripple model applies Q/K normalization and local-layer RoPE before calling `RadixAttention`; full-attention layers intentionally omit RoPE. Its explicit head scaling and sliding-window size are passed through that common layer. There is no separate required NoPE rotation omitted by the TRTLLM backend. This does not rule out a kernel or metadata error on the resulting shapes.
* The control changed multiple coupled settings: backend, page64 and verification mode. The smoke outcomes alone cannot isolate which setting, graph interaction or underlying kernel is responsible.

**Verdict:** no obvious configuration mistake was established in this bounded inspection. Cache-page mapping, graph/verification metadata, mixed-prefill/decode layout, and FP8-scale handling are hypotheses only. Do not claim an identified root cause, silently disable quality checks, or invest more GPU runs on this branch without a concrete source-backed correction. No code fix, model port, remote mutation or extra benchmark was attempted here.
