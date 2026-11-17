# Long-context decode profile 021

The draft attention backend is worth one bounded bridge experiment. Its attention kernels cover **5.735%** of complete long-context decode cycles, compared with 0.281% in short profile 017. This is a scope measurement, not an observed speedup: halving all draft attention would yield only **2.952%** cycle improvement if acceptance and every other operation stayed fixed. A 3% cycle improvement needs approximately **2.032x** acceleration of that scope. Ideal removal gives an optimistic 6.084% ceiling.

The primary reports 114544 prompt tokens, capture after 516 reasoning tokens, 16 profiler iterations, natural completion at 4890 output tokens, and a sampled whole-run peak of 68,672,094,208 bytes. This trace uses the 016 CUTLASS path, FP8 draft weights, BF16 draft KV, and seven speculative tokens. Profiler output speed is not a ranking measurement, and the scope cannot be transferred numerically to width15 without another measurement.

## Measured denominator and attribution

The SQLite SHA256 is `ba57b922ea529ed1bd43e94b7414f6dd371bc4dc1ded5ae15243802cf9639f19`. `analyze_attention.py` verifies that hash and the inventory hash. It discovers graph roles afresh: the target has 16 launches inside `execute_context_0(0)_generation_1(8)`, with 160 NVFP4 GEMMs and 80 attention calls per launch; the draft has 36 FP8 GEMMs and five attention calls per launch. Their IDs happen to be 977 and 983 again; no prior graph ID is used as an input selection rule.

The interval from the first target launch's first kernel to the last target launch's first kernel is **682729890 ns**, or **15 complete cycles averaging 45.515326 ms**. Layer labels follow the pinned model configuration and observed operation order: target `[SWA,SWA,SWA,SWA,full]` repeated16 times, draft four SWA layers then one full NoPE layer. Every selected attention/store node occurs16 times in the capture. The complete-cycle window includes15 occurrences per layer. This is source/order attribution, not recorded tensor dimensions or a module-labeled NVTX trace.

| Scope | Short017 ms/cycle | Long021 ms/cycle | Long cycle coverage |
|---|---:|---:|---:|
| Target NVFP4 GEMMs | 20.12655 | 20.08379 | 44.125% |
| Target FP8 GEMMs | 10.24263 | 10.23471 | 22.486% |
| Target16 full attention layers | 0.34191 | 3.46089 | 7.604% |
| Target64 SWA layers | 1.38411 | 1.40444 | 3.086% |
| Draft FP8 GEMMs | 3.08233 | 3.08272 | 6.773% |
| Draft one full attention layer | 0.02065 | 2.24793 | 4.939% |
| Draft four SWA layers | 0.09181 | 0.36227 | 0.796% |
| Target full/SWA KV stores combined | 0.27470 | 0.26734 | 0.587% |
| Draft full/SWA KV stores combined | 0.01712 | 0.01670 | 0.037% |

Short017 cycles averaged39.994126 ms. Most of the approximately5.52 ms growth is in full target and draft attention; GEMM durations remain nearly unchanged. Cross-trace contexts and trajectories differ, so this is a diagnostic comparison, not a matched performance claim. Category coverage uses interval unions; category sums can overlap across streams and should not be interpreted as additive wall time.

The draft's attention kernels are FlashAttention BF16 `flash_fwd_splitkv_kernel` symbols, with four SWA signatures and one full signature. No separately named attention-combine kernel appears; the only symbol containing `combine` is `_combine_sampled_and_draft_tokens_kernel`, which belongs to token selection. The target's attention kernels are XQA `kernel_mha` symbols, also distinguishable by full/SWA signature and source order. A `splitkv` name does not prove a separate combine launch occurred. Tensor-layout kernels containing `split` and the draft LM-head's cuBLAS `splitKreduce` are not relabeled as attention. KV stores are attributed separately, including five context stores followed by five query stores in draft layer order. The JSON reports the no-recorded-GPU-activity fraction and raw capture diagnostics; missing recorded activity is not proof of CPU overhead.

## Controlled backend proposal

For a width15 candidate, retain the entire chosen control configuration and graph coverage through32. Add only `"attention_backend":"FLASHINFER"` inside `--speculative-config`, keeping `"quantization":"fp8_per_channel"`, `"num_speculative_tokens":15`, and `"kv_cache_dtype":"bfloat16"`. This BF16 bridge separates a backend effect from cache precision. Only if it qualifies and is not slower should a separate immutable candidate change draft KV alone to `"fp8_e4m3"`.

The exact pin accepts these independent draft fields (`vllm/config/speculative.py:548,552`). FlashInfer advertises BF16/FP8 KV and noncausal support (`vllm/v1/attention/backends/flashinfer.py:631,679`). Its SM120 XQA gate supports noncausal uniform-batch graphs when DCP is1, head dimension128 satisfies the16..256/multiple16 gate, and TRTLLM attention is not disabled (`:840,1307`). `vllm/utils/flashinfer.py:868` selects XQA decode on SM12x; do not force SM100-only TRTLLM prefill. Width15 requires query/capture capacity32 for C2. Runtime must confirm selected kernels, graph capture, feature behavior, capacity and memory. No source support is a runtime pass.

The mixed layer/window and noncausal semantics come from `qwen3_dflash.py:85,139,354`; DFlash2 inherits that model, and `ricursive_dflash2.py` restores the full layer's NoPE behavior. Preserve the draft's four4096-window layers and full final layer. Do not replace this with a16K max-model-length setting: that is not a rolling draft window. Changing FP8 KV can change draft acceptance; default scale1.0 is not a calibrated draft KV scheme. Keep the target's checkpoint format, target FP8 KV, and backend unchanged.

## Reproduction and limits

Generate the generic read-only inventory with `../fp8-profile-attribution-v001/inventory.py` and `../fp8-profile017/baseline_trace_helpers.py`, then run `analyze_attention.py` against the exact SQLite and pinned target/draft config JSONs. The same analyzer produces `short017-comparison.json` from the hash-pinned017 SQLite; no graph IDs or per-layer timing values are transferred. Config hashes and every selected attention node/symbol are in the outputs. The raw binaries stay outside Git under `outputs/profiler-artifacts/profile021/`.

Source pin: vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`. Target revision `b23d6f294102d2266a77f166bd0a35574579810b`; draft revision `35609b3be3dd08a822b3ba1257c1ea5dd6f87632`. The source analysis performs no remote calls or GPU execution. Model semantic correctness and unprofiled output TPS remain the promotion gates.
