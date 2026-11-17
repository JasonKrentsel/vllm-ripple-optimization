# Independent final evidence review procedure

This is a CPU-only plan for reviewing the selected deployment after its evidence is archived. It makes no runtime pass claim. Do not submit prompts, reset caches, query GPU state, restart a server or inspect unseen heldout answers to tune a configuration. Root owns all live actions. Review the original attempts and any explicitly labeled repetitions; never replace a failure with a later retry.

Completed source checkpoint: `028-INPUTS-REVIEW.json` independently verifies and materializes all319 exact input files, all six runtime source-manifest closures, and equality of028 command/environment to archived026. Runtime evidence remains separate. Temporary materialization roots were discarded; original input archives remain unchanged. The first local audit helper used the wrong base for the nested context source lock; correcting it to that lock's package root made the full audit pass without changing any production bytes.

## 1. Bind the final serving configuration and source epoch

Expected run: `candidate-vllm-final-width15-028`. Root reports the initial complete final epoch has 319 files and manifest SHA256 `445bc3df2321643b648d265cfb0b7fde7539bec70a86fe3e2da54b16f77cd626`; verify the actual archived bytes before relying on either claim. Verify the paired `source_snapshot` TAR size/hash, every regular entry path/size/hash and source-lock closure using the existing `reproducibility/materialize-inputs-v001/materialize_run_inputs.py --verify-only`. Materialize only into a new isolated CPU root if needed. No model download or package installation is part of this review. Preserve original archives.

Compare the actual final config's `command` and `env` objects to archived026: exact equality is expected. Non-serving run ID/hypothesis may differ. Inspect the manifest-bound config, not just a matching filename. Required serving tuple includes max model length131072, two sequence slots,1024 batching budget, FP8 target KV, preserved RedHat mixed target quantization, DFlash15, online FP8 draft weights with BF16 draft KV, graph sizes1/2/8/16/32, prefix/hybrid caches and the reviewed Ripple prefill parser/XGrammar combination. Confirm exact model revision, tokenizer, environment lock/wheel identity, plugin bytes and actual startup dispatch from the archived source/metadata/logs. A successful source comparison alone is not a runtime feature result.

The final config must retain `memory_limit_bytes:70000000000` and `max_runtime_seconds:null`. A persistent server is expected to remain **ready**, so do not demand `server_exited` or stop it to satisfy a reader designed for completed experiments. Bind the supervisor/server PIDs, GPU UUID, config and epoch in per-stage snapshots. Confirm process continuity from saved evidence; distinguish this from a fresh live `/proc` verification.

## 2. Verify whole-device memory and uninterrupted execution

Use each complete stage snapshot plus the continuous guard's accumulated history through the final checkpoint. Recompute the peak of `max(NVML.used,total-free)` in bytes, require every observed value strictly below70,000,000,000, and retain samples bracketing each request interval. Confirm no missing GPU observations, memory-triggered stop, server restart, OOM, abort, or unexplained timestamp gap. The guard's sampled maximum is additional evidence, not a substitute for complete stage coverage. Report the sampling interval and its inability to exclude shorter transients.

For counter evidence, verify the expected vLLM engine series are present at both ends, finite, nonnegative, integer-valued and monotonic, with stable coverage. Require zero preemption increase for capacity/performance qualification. A missing or reset counter is unverified, not zero. Relate engine counter deltas to exclusive workload intervals and avoid attributing unrelated traffic to a request.

## 3. Review strict dual-context capacity independently

Hash-bind both actual requests, prepared fixtures and saved local tokenizer counts. Confirm independent contexts with little shared prefix, actual server prompt counts, each prompt plus generated output within131072, and two near-limit windows with reserved generation. Forced-length capacity traffic is a capacity test, not a natural quality or speed result.

Rerun the **manifest-pinned** `capacity_evidence.audit(summary,samples)` function on a copy/read-only imported module and save its returned JSON in the review directory. Do not call its CLI on the original archive because it writes there. Confirm positive intersection of actual output intervals, running-request samples of at least2 **inside** that intersection, two complete responses and zero observed preemptions. Request dispatch overlap or an unrelated maximum running gauge alone is insufficient. Inspect raw streams/usage and reserved output counts as well as the harness pass flag. Report measured overlap duration and the sampled nature of the evidence.

## 4. Review required features on this exact process

Keep a per-feature evidence table for plain output, JSON-schema output including nested/adversarial cases, ordinary tool calls, tool response replay, streaming, reasoning history retention, and explicit thinking plus schema. Bind actual payloads and source pins to028. Check final JSON values against the schema, tool argument/name and returned tool result, natural termination where required, nonempty reasoning for explicit-thinking probes, clear-thinking negative controls where supplied, and actual request-level speculative counts. A request that returns valid JSON after silently suppressing reasoning does not establish reasoning-plus-schema support.

Separate interface support from model semantic failures: wrong arithmetic, invalid generated code, cap exhaustion and transport/parser errors have different implications. A cap is inconclusive quality under that output budget. Preserve ordinary modes as well as the opt-in reasoning/schema path. Record speculation activity per scenario; positive counters do not independently establish a speed benefit.

## 5. Review heldout long-context quality

Wait for the first heldout attempt to finish before inspecting its answer/oracle artifacts. Bind prepared data, real-tokenizer audit and the exact `heldout-long-quality-v001/source-lock.json` chain. Both prompts must satisfy the prepared126944-token target/tolerance, independent prefix constraint and reserved4096 output within131072. Match source epoch and the actual supplied cache-reset evidence; the heldout runner only records that evidence's hash.

After source verification, rerun the pinned `assess(fixture,response)` oracle on saved responses. Require exact whole-answer JSON with the integer-only early/middle/late/checksum contract, natural stop, stream terminator, reconciled actual usage, active speculation on both requests and complete memory/interruption evidence. Preserve schema mode as recorded. An optional schema repetition is a regression/feature test, not another unseen heldout trial. Report observed output overlap honestly; this quality gate does not replace the separate forced dual-capacity proof. No output-speed ranking comes from this package.

## 6. Review final agentic suite without changing its evaluator

Expected controller SHA256: `262be1fd366faf7618ae70561ab350e5233061a5e6af9f070de68bd4e5330848`; source-lock SHA256: `b9d0233eedafb765a32bfa86ea5eb5dfd103b106c6d1794ddd049774c30f50ad`. Verify all31 lock references plus the lock itself against the final source snapshot. The heldout task byte pin is `c3c3dcb2a8d266a63af2a97c2deb4242844fc5aff1f1b9073905d7b27d0769c6`; selected worker is `7b45e098ddadcf0b71ad50794331aca42be9939d70dfa4efe67b8673f5d4e011`. Do not substitute normalized Git task bytes or the earlier worker.

Confirm C2 was the first use, with task bytes/caps frozen beforehand. A C1 repeat must reference the completed original C2 controller summary and is labeled a repeat. Inspect controller start/end/step times, exact interpreter path, explicit runtime limit, supplied source-epoch hash, owned reset, benchmark return code and post-suite snapshot. `controller_pass` only establishes its stated execution/coverage checks; independently verify all12 task outcomes and raw traces. Failed-suite snapshots/fallbacks must remain archived; a fallback is not equivalent to a successful full snapshot.

For each tool task, inspect the actual assistant tool-call arguments, isolated worker execution/test results, tool response appended to subsequent messages, and final result. Retain per-turn caps and the eight-turn limit. Where independent replay is needed, use the exact frozen worker/tests on saved code in isolated CPU subprocesses; do not expand builtins or alter oracle expectations after seeing heldout results.

Recompute raw cumulative stream accounting and phase metrics using the pinned analyzer/binder. Keep successful task-completion latency, TTFT, first useful tool call, reasoning interior TPS, final/output TPS, aggregate concurrency evidence and request-wide speculative statistics distinct. SSE events are not tokens; subtract the first actual token burst. C2 labeling alone is not proof of simultaneous output, so inspect actual intervals/running samples and report unavailable overlap. Never relabel whole-request speculative acceptance as reasoning-phase acceptance. Rank only correctness/accounting-qualified results and retain every cap/error in denominators.

## 7. Produce the handoff verdict

Save an append-only JSON/Markdown review binding source and raw artifact hashes, with each gate marked passed, failed or unverified. Summarize exact observed peak bytes, capacity overlap, required feature interactions, heldout success counts, caps and per-category rates. Keep the chosen balanced default and optional long-C2 scheduling profile distinct. The selected deployment can be useful despite model failures, but no claim that all heldout tasks passed is permitted unless the original evidence proves it.

For the eventual72GB port, refer to `research/72gb-portability-v001`: preserve the validated effective requested-memory budget66,794,182,411bytes and VMM mode, computing utilization from the actual new CUDA-visible denominator in a separate exiting subprocess. Do not blindly copy0.655 or substitute an explicit KV byte cap that disables extensible KV. This RTX6000 evidence proves neither72GB-card throughput nor deployment reliability; rerun the exact memory/capacity/features on that hardware.
