# Remaining work in FP8 draft profile 017

This is a short C1 decode diagnosis, not an unprofiled speed comparison. The same 15 complete cycles used in the original attribution span 599.912 ms, averaging 39.994 ms. Graph roles were discovered from this trace's NVTX and kernel ordering; they were not copied from 008. `whole_cycle.py` verifies the raw SQLite hash before classifying kernels and emits `whole-cycle.json`.

| Scope | Kernel work per cycle | Fraction of cycle covered | Scope speedup needed for 3% cycle speedup |
|---|---:|---:|---:|
| Target NVFP4 MLP GEMMs | 20.127 ms | 50.324% | 1.0614x |
| Target FP8 projection GEMMs | 10.243 ms | 25.610% | 1.1283x |
| All draft FP8 GEMMs, including context projection | 3.082 ms | 7.707% | 1.6075x |
| Target attention | 1.726 ms | 4.316% | 3.0759x |
| Target unresolved other kernels | 1.284 ms | 3.211% | 10.7457x |
| Target FP4 quantization, including fused kernels | 0.789 ms | 1.974% | Below 3% ceiling |
| Draft opaque GEMM and reduction | 0.681 ms | 1.704% | Below 3% ceiling |
| Outside-graph opaque GEMM, probable target LM head | 0.681 ms | 1.702% | Below 3% ceiling |
| Target KV stores | 0.275 ms | 0.687% | Below 3% ceiling |
| Draft attention | 0.112 ms | 0.281% | Below 3% ceiling |

Each fraction uses that category's interval union divided by the complete-cycle window. Categories can overlap across streams and must not be summed as wall time. Kernel symbols and graph membership establish the typed GEMM categories; source structure supplies module-level interpretations. Opaque kernels are deliberately not assigned exact tensor dimensions. Unresolved kernels are not one actionable optimization.

The speedup column applies Amdahl's formula while holding accepted tokens per cycle and all other work fixed. Numerical changes can alter acceptance and reasoning trajectories, so these are prioritization estimates, not output-TPS predictions. The GPU activity union covers 98.531% of the window. The remaining 1.469% is not proof of CPU overhead; even deleting it entirely would have a small short-cycle ceiling.

Priorities from this evidence:

1. Try the isolated cuDNN NVFP4 backend in `CUDNN-TRIAL.md`. It touches the largest measured scope without changing checkpoint format or draft quantization. Prior B12x trials regressed; the default FlashInfer path was already autotuned. Neither another B12x retry nor simply enabling autotuning is a new supported hypothesis.
2. Keep target FP8 projection tuning conditional on actual SM120 and checkpoint-layout eligibility. No unverified SM100 kernel substitution is proposed here.
3. Defer the FP8 draft context-projection plugin for short C1 decode. Its five context QKV GEMMs, quantizers, and concatenation occupy only 0.665% of this cycle; this is narrower than all draft GEMMs in the table.
4. Profile long-context decode before moving draft attention to another backend merely to enable FP8 draft KV. The short trace gives only a 0.281% draft-attention scope and does not establish long-context cost.

A long diagnostic should keep the 016 precision, width 7, graphs, and backends; use one independently prepared approximately 114.5K-token lane, wait for 512 reasoning tokens, then capture the same bounded number of iterations. Separate the target's 16 full-attention and 64 sliding-attention layers by source order, and the draft's one full-attention and four sliding-attention layers. Include KV-store and split/combine work. Compare growth in attention and cycle envelopes against short 017; do not rank profiler TPS. This diagnoses long decode, not the earlier prefill phase.

Adaptive verification is not a drop-in flag for the current SM120 FlashInfer backend: its `supports_device_cpu_query_lens_mismatch` returns false outside the SM100 family at this pin. A different attention backend plus variable-length graph validation is a separate compatibility experiment. This note does not claim that DFlash universally lacks adaptive verification.

Sources are the exact vLLM commit `2deea9af98f5d26334fa98cde44df2db4a09ba72`, the hash-verified 017 SQLite, and the source/role evidence linked in `README.md`. The scheduler fairness option is audited separately in `SCHEDULER-FOLLOWUP.md`.
