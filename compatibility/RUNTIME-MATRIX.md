# Runtime compatibility matrix

This snapshot consolidates locally archived evidence through the rejected SGLang004 XQA candidate. **There is no engine winner yet, and speculative acceleration remains unproven without matched no-speculation controls.** Positive verification/acceptance counts establish that speculation ran; they do not establish that it made generation faster.

All five archived configurations below use the exact Red Hat mixed attention-FP8 / MLP-NVFP4 checkpoint and FP8 target KV on the RTX PRO 6000 Blackwell SM120. Draft checkpoint weights remain BF16. The memory ceiling is 70,000,000,000 bytes, including the whole device. Reported peaks are sampled NVML whole-device measurements, not mathematical bounds on every transient allocation. Lower usage is not a speed score.

Engines: vLLM `0.34.0rc1.dev643+g2deea9af9`; SGLang `0.5.19`, commit `0bcd822377da7b5718e674eaf9c870d349424dd1`, with the separately audited existing quantization-aware vendor adapter. This is not the older BF16-only adapter. Target/draft revision pins and exact launch commands are retained in each result directory's config/manifest.

## Configuration and memory

| Archived run | Draft cache / block | Execution configuration | Full-run sampled peak bytes | Decimal GB / MiB | Disposition |
|---|---|---|---:|---:|---|
| vLLM004 | BF16 / 8 queries, 7 draft tokens | Target FlashInfer; draft FlashAttention2; graphs; two scheduler slots; prefill1024 | 68,416,176,128 | 68.416 / 65,246.75 | Preserved baseline; stopped normally, exit0 |
| SGLang001 | BF16 / 8 queries | Target FlashInfer; draft Triton; eager; two slots; prefill2048 | 69,824,675,840 | 69.825 / 66,590.00 | Loading/authentication established; superseded before full qualification |
| SGLang002 | FP8 / 8 queries | Same basic backends; eager; two slots; prefill2048; 16K compact draft history | 69,782,011,904 | 69.782 / 66,549.31 | Feature probes passed; rejected for two-request capacity failure |
| SGLang003 | FP8 / 8 queries | Full target-verification and draft graphs; three scheduler slots; **two tested requests**; prefill1024; 16K compact draft history | 69,316,444,160 | 69.316 / 66,105.31 | Strongest SGLang qualification so far; stopped deliberately after tests |
| SGLang004 XQA candidate | FP8 / 8 queries | FlashInfer prefill; `trtllm_mha` decode/verification; page64; Triton draft; graphs; static ragged-verify mode | 68,669,145,088 | 68.669 / 65,488.00 | **Rejected:**3/4 smoke checks failed; stopped before capacity testing |

The SGLang supervisors were deliberately stopped by the primary agent. Their recorded exit `-9` does not itself indicate an unexpected crash. SGLang002's separate scheduler capacity abort is a real failed test. SGLang003's three scheduler slots provide allocation headroom; no three-request 128K capacity claim is made.

SGLang003's target loader records all **2003/2003 parameter names loaded**. Its startup log records target verification graph capture for batch sizes1/2, draft graph capture for batch sizes1/2, and the greedy/sampling selector folded into the draft graph. Runtime decode log entries report graph execution. Those are runtime observations, not just configured flags.

## Feature evidence

| Requirement / interaction | vLLM004 | SGLang001 | SGLang002 | SGLang003 |
|---|---|---|---|---|
| Exact target loads on SM120 | Passed | Passed | Passed | Passed; full parameter-name coverage recorded |
| Target FP8 KV with matching DFlash2 draft | Serving passed | Loaded; broad generation unverified | Serving and active verification passed | Serving and active verification passed |
| Ordinary streaming | Passed smoke | Unverified beyond ready/auth | Passed smoke | Passed smoke |
| Nested JSON-schema output, including conflicting instruction | Passed smoke | Unverified | Passed smoke | Passed smoke |
| Actual tool execution and follow-up response | Passed smoke | Unverified | Passed smoke | Passed smoke |
| Multi-turn assistant reasoning field accepted in tool history | Passed tool round trip with `reasoning_content` present | Unverified | Tool round trip passed | Passed tool round trip with `reasoning_content` present |
| Deliberately retained/cleared reasoning sentinel in rendered history | Separate tokenize probe passed for both-alias fixtures; caveat below | Unverified | Not established by the reviewed archive | Not established by the reviewed archive |
| Explicit reasoning followed by schema-constrained final answer | **Not passed by the deployed native parser**; direct schema replies produced zero reasoning tokens | Unverified | Native explicit-prefill probe passed | Native explicit-prefill long-context probe passed |
| Two independent near-limit requests complete with overlapping decode | Passed strict counter-based audit | Unverified | **Failed:** one request aborted by logical KV allocation | Passed completion/running-overlap checks; retraction evidence is conditional, not numeric-zero measured |
| Measured improvement versus speculation off | **Unverified** | Unverified | Unverified | **Unverified** |

Feature smoke is not an exhaustive proof of every schema/tool/reasoning combination. The tool round trips exercise a real tool and replay assistant reasoning; they do not independently prove all historical reasoning survives rendering. vLLM's separate `/tokenize` sentinel probe made no generation calls and explicitly reports that it does not independently prove chat-completion normalization. Its both-alias cases passed all four retain/clear controls; the legacy-only tokenize alias behaves differently from the chat normalization path, as documented in `reasoning-history.md`.

The optional vLLM thinking-parser plugin **v002 passed ten CPU parser/grammar checks** against the installed engine/tokenizer, including cross-token schema boundaries and default tool/reasoning parity. It was **not deployed or GPU-tested** in vLLM004 and cannot upgrade the baseline's runtime interaction status. Its CPU report is `environment/parser-cpu-report-002.json`; candidate SHA256 is `de648a550ca17f099b2cd23845c5b37a70ddade11b0babfaa9eabbfc8d165ec7`.

### SGLang004 XQA regression

The changed backend/page configuration loaded and stayed within the memory limit, but only the two-token `READY` stream passed. The nested-schema response was valid JSON with an incorrect first item name (`":"`); this is a semantic failure, not by itself proof that schema masking was absent. The conflicting-instruction schema case exhausted2048 output tokens with whitespace/repetition and incomplete JSON. The tool case emitted960 tokens of garbled content and no tool call. The combined smoke result was1/4, so this candidate was abandoned before capacity or performance qualification. These regressions reject **this configuration**; they do not erase SGLang003's passing feature tests.

A bounded source inspection found no obvious wrong-architecture flag: the pinned TRTLLM MHA implementation explicitly supports SM120 XQA, sliding-window attention, FP8 scales and NHD layout. Ripple applies NoPE/RoPE before invoking the common attention backend. Cache-page mapping, graph/verification metadata, mixed-backend layout or FP8-scale handling remain possible failure locations, **not diagnosed causes**. No fix, model port or additional GPU test was performed. See `SG004-XQA-FAILURE.md`.

## Two-request capacity evidence

Both completed capacity workloads used independent contexts with prompt counts **128,992 / 128,991**, each generating **2048** tokens within a 131072-token total window. Thus the actual total was 131040 / 131039 tokens per request, with headroom for template/token-count variation.

| Observation | vLLM004 | SGLang003 |
|---|---:|---:|
| Output-interval overlap | 17.019 s | 33.016 s |
| Running gauge during overlap | At least2 observed | At least2 observed; 111 correlated samples |
| Capacity-test sampled peak | 67,164,438,528 bytes | 68,723,671,040 bytes |
| Interruption evidence | Measured zero preemption-counter delta | Retraction series absent; no numeric delta |
| Original completion/memory/overlap checks | Passed | Passed |
| Strict counter-based gate | Passed | **False by definition**, because counter is absent |

SGLang003's archived post-test snapshot has the same supervisor/server identities and a scheduler process identity. Its complete captured startup-to-post-test log contains zero matches for all six audited retraction/abort warnings. The full post-test metrics snapshot still has no `sglang:num_retracted_requests_total` series. Exact SGLang/Prometheus sources explain that the labeled series is instantiated only on a positive retraction event. This provides **conditional source-and-log evidence consistent with no retraction**, provided log capture and engine-epoch continuity hold. It is not a measured zero; no full starting metrics scrape exists. See `sglang-retraction-counter.md` for the audit conditions. The original strict gate remains unchanged.

Both capacity runs deliberately forced output length, and their `retrieval_answers` checks are false. Capacity completion is therefore not a semantic-quality pass. Natural-completion quality was tested separately.

## Model answer quality and observed speed

| Test | Result | Interpretation |
|---|---|---|
| vLLM004 agentic tuning, concurrency1 | 10/12 passed; `general_field_projection` and `general_time_order` failed | Semantic answer failures; required streaming/schema/tool mechanisms passed their separate probes |
| SGLang003 agentic tuning, concurrency1 | 11/12 passed; `general_time_order` failed | Semantic answer failure; not evidence that tool calling or schema support is absent |
| SGLang003 agentic tuning, concurrency2 | 11/12 passed; `general_time_order` failed | Same semantic failure in the concurrent run |
| vLLM004 long structured retrieval | Correct final JSON; 122741 prompt tokens,36 completion tokens,0 reasoning tokens; speculation active | Direct structured retrieval passed |
| vLLM004 long structured checksum | Completed but incorrect final values; 122746 prompt tokens,18 completion tokens,0 reasoning tokens; speculation active | Semantic failure plus unproven reasoning/schema interaction; no blanket inference that FP8 is invalid |
| SGLang002 short explicit thinking + JSON | Correct6668;90 completion tokens, nonempty reasoning;19 verification rounds,71 accepted draft tokens | Native reasoning/schema interaction passed |
| SGLang003 long explicit thinking + JSON checksum | Correct final JSON, nonempty streamed reasoning;122749 prompt tokens,113 completion tokens;17 verification rounds,95 accepted draft tokens | Long-context reasoning/schema/verification interaction passed |

The long structured reasoning test reserves output space inside the 131072-token window; its exact prompt length is122749, not128992. SGLang does not provide a separate reasoning-token usage total for this test; the archive records307 reasoning characters. Do not equate113 total completion tokens with113 reasoning tokens.

SGLang003's two **naturally completed, independently oracle-checked** reasoning-v2 tasks provide these preliminary single-stream measurements:

| Task | Observed inner-reasoning tokens | Inner-reasoning interval | Reasoning tokens/s | Quality |
|---|---:|---:|---:|---|
| 6×6 optimal assignment | 7105 | 101.798 s | **69.795** | Optimal assignment/cost verified |
| Six-job resource schedule | 3585 | 64.382 s | **55.683** | Optimal feasible schedule verified |

These are short-prompt, concurrency1, single-repetition observations. The metric uses cumulative server output-token counts over unambiguous reasoning-only stream intervals, excludes prefill/final-answer and ambiguous boundary bursts, and counts the **interior interval**, not the entire reasoning block. Whole-request draft acceptance is not attributed specifically to that phase. They are valid preliminary speed/quality observations, not evidence of superiority over vLLM or of improvement over no speculation.

The earlier hard reasoning-v1 tasks all exhausted the16384-token output cap without a verified final answer. Their observed interior rates—94.037,62.159 and78.122 tokens/s—are **diagnostics only** and are excluded from quality-gated ranking. The domino run also exhibited literal repetition, as observed by the primary agent; a repeated truncated block cannot establish useful reasoning performance.

## Measurement limits and next comparison

SGLang's reported proposed-draft denominator is configured width multiplied by verification rounds; its response schema does not expose an actual verified/proposed counter equivalent to vLLM's. Keep those actual fields unknown and retain the raw `sglext` payload. Accepted drafts count verifier acceptance before terminal/grammar trimming and may exceed useful emitted drafts. Do not rank engines by nominal acceptance percentages alone.

The earlier vLLM harness's `(N−1)/(last−first stream event)` value is an explicitly labeled estimate affected by multi-token SSE bursts. Do not compare it directly with the newer cumulative-token inner-phase rates above. Matched vLLM/no-spec runs with the frozen newer workload/measurement code remain necessary. Required quality, two-request capacity, memory and feature interactions remain qualification gates.

Primary-reported next run: unchanged vLLM005 was launched to obtain matched natural-reasoning measurements after the XQA rejection. Its results and no-speculation controls are not yet included in this matrix. SGLang003 remains the passing SGLang feature/capacity candidate. The archive snapshot here is not an instruction to alter the currently running server.

## Evidence locations

Paths below are relative to `outputs/ripple-inference/`. Local file hashes and extraction time are saved in `outputs/compatibility/runtime-matrix-evidence.json`.

* `results/baseline-vllm-dflash-fp8kv-004/`: `state.json`, `config.json`, `smoke/summary.json`, `capacity-cold-001/{summary,capacity-evidence}.json`, `reasoning-history/report.json`, `agentic-tuning-c1-001/summary.json`, and long-quality `quality-result.json` files.
* `results/baseline-sglang-dflash-fp8kv-001/`: `state.json`, `config.json`, `auth-check.json`, and `server.log`.
* `results/baseline-sglang-dflash-fp8kv-002/`: `state.json`, `config.json`, `ASSESSMENT.md`, `smoke/summary.json`, and `structured-reasoning/summary.json`.
* `results/baseline-sglang-dflash-fp8kv-003/`: `state.json`, `config.json`, `server.log`, `smoke/summary.json`, `capacity-cold-001/{summary,capacity-evidence}.json`, `agentic-v2-c1/summary.json`, `agentic-v2-c2/summary.json`, `long-structured-reasoning/summary.json`, `reasoning-speed-c1/summary.json`, `reasoning-v2-speed-c1/summary.json`, and `evidence-post-all-tests/{snapshot.json,metrics.txt,server.log}`.
* `results/candidate-sglang-xqa-fp8kv-004/`: `state.json`, `config.json`, `server.log`, `smoke/summary.json`, four smoke `response.json` files, and the before-test/rejected-smoke evidence snapshots.
* `environment/parser-cpu-report-002.json`: CPU-only optional vLLM parser result.
