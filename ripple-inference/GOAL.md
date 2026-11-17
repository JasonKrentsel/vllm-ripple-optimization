# Ripple inference optimization goal

Current control state: **deployment handoff completed on2026-11-17**. The owner requested no further agentic measurement and prioritized the RTX PRO5000 Blackwell72GB deployment guide and main-branch release. The pinned standard/fair portable launcher and guide are now prepared and independently CPU-reviewed. Pod A's persistent028 service passed serving/protocol, independent dual128K capacity and sampled70GB memory checks; Pod B is stopped. Actual72GB hardware execution remains untested. No additional optimization or benchmarks are scheduled by this handoff; continue only under a subsequent user request. Answer grades remain annotations under the latest instruction.

Authorized by the user on November 16, 2026. This is the operational prompt for the active goal and its subagents.

Start: 2026-11-16 21:09:59 UTC / November 16, 1:09:59 PM America/Los_Angeles.
Historical planning deadline: 2026-11-17 07:09:59 UTC / November 16, 11:09:59 PM America/Los_Angeles. The latest user instruction relaxes this schedule for the accepted steps 1-5.
Original planning period: ten hours. The user subsequently authorized completion of steps 1-5 and explicitly relaxed the schedule. Complete those controlled comparisons and validation without an artificial cutoff; stop or pause when requested. Do not create a second goal for repeated authorization.

## Latest answer-quality steering

The user clarified on2026-11-17: answer correctness is not the optimization objective or a speed-ranking gate. Keep target/draft quantization fixed. Record answer grades, natural lengths and output caps as annotations; do not spend further work optimizing answers or infer a quality regression solely from a failed answer. This supersedes earlier instructions treating semantic task correctness as a required speed qualification. Source/input equivalence, valid stream/token accounting, required structured-output/tool protocols, real concurrency and the70,000,000,000-byte memory bound remain strict. Preserve old graded reports unchanged and add separately labeled all-output analyses. A capped output can have measured decode TPS but is not a naturally completed task. Do not claim answer equivalence: different trajectories were observed.

## Objective

Latest scope change on 2026-11-17: the user selected **vLLM only** and pinned the FP8 drafter as the default for further tuning. Preserve SGLang evidence for reference, but do not spend further experiment time on SGLang. Preserve the BF16 draft baseline as a control. The user authorized renting one additional 96GB pod and delegating experiments across both. Pod A is f5dqvqsijhn3ep (root owner); pod B is 3r67e0gprvh2ct (reference_guide owner). Root retains account-level provisioning. Use separate branches/worktrees, preserve controls and merge reviewed winning candidates into main.

Latest user steering: **output speed is the objective; memory is only a constraint.** Rank qualifying configurations by measured output tokens/second, reporting single-stream decode and aggregate output throughput at concurrency two across general, reasoning, code, and long contexts. Use all of the allowed memory when doing so improves speed. Do not award a configuration a better optimization score for using less memory. Memory tuning is only for feasibility, stability, or enabling a faster configuration. Preserve required feature behavior and quality checks; latency and successful task time remain supporting metrics, not a substitute for the output-speed objective.

User clarification after initialization: the existing vLLM setup is disposable and does not need to be reproduced. Create a NEW pinned nightly vLLM baseline on the idle pod. Maintain a Git repository with exact dependency/model/image pins, hashes, rebuild instructions, and commits for tested experiments. This clarification supersedes requirements below to locate or preserve the user's previous server. Preserve the NEW measured baseline for subsequent comparisons. External registries or archived copies are still required to restore dependency and model bytes; do not promise dependency-free or permanently available builds.

Produce the fastest validated deployment of RedHatAI/Ripple-65B-Preview-NVFP4 on the existing single RTX PRO 6000 Blackwell 96 GB Runpod GPU, under a memory budget suitable for an eventual 72 GB card. Establish and preserve a new pinned vLLM baseline. Audit vLLM and SGLang compatibility before benchmarking; promptly exclude SGLang if the exact required configuration needs a model-support port. Maximize measured output tokens per second by workload and concurrency, with task correctness and required capabilities as qualification gates.

## Mandatory requirements

1. Use the exact Red Hat NVFP4 target checkpoint, initially revision b23d6f294102d2266a77f166bd0a35574579810b. Preserve its mixed attention-FP8 and MLP-NVFP4 format; do not substitute Ricursive's larger ModelOpt checkpoint or dequantize the target silently.
2. Use FP8 target KV cache, recording its actual dtype, scale source, and attention backend. Inspect whether calibrated scales are supplied. Validate quality as well as loading.
3. Support at least two simultaneous independent requests, each with a 131,072-token total context window. Prompt plus generated output must fit that window. Test concurrent near-limit contexts with reserved generation space; queued or serialized requests do not establish simultaneous capacity. Use distinct contexts for the capacity test so prefix sharing cannot conceal insufficient memory.
4. Keep total GPU usage below 70,000,000,000 bytes (conservative literal interpretation of 70 GB). Include weights, target and draft KV, temporary activations, graph pools, CUDA/runtime allocations, and other GPU allocations. Do not treat a memory-utilization flag as sufficient proof. Record MiB and bytes explicitly, startup/steady/peak measurements, and reject over-budget candidates. A fit on this GPU is not proof of performance or reliability on the eventual 72 GB card.
5. Provide working speculative decoding that improves measured speed for relevant workloads. Start with the downloaded matching BF16 DFlash2 draft, revision 35609b3be3dd08a822b3ba1257c1ea5dd6f87632. Compare to speculation disabled; record proposed/accepted token counts and denominators. Do not substitute simulated acceptance for real performance or quality results.
6. Support JSON-schema constrained output, tool calling, streaming, and multi-turn reasoning. Verify these in the chosen serving configuration, including interactions with speculative decoding. Reject silent fallbacks that break required behavior; report cases where speculation is disabled or ineffective.
7. Create and preserve a new pinned vLLM baseline: save exact launch/configuration, package and image revisions, model/tokenizer revisions, and passing responses before tuning. Use separate candidate environments and immutable experiment configurations. The user explicitly waived preservation of the previous disposable nightly deployment.

## Compatibility gate

Check the exact tuple: model architecture + checkpoint format + target/draft versions + GPU SM + attention/GEMM backends + FP8 KV + speculation + structured output + tools.

Classify each capability as source-supported, runtime-passed, runtime-failed, or unverified. General engine support for NVFP4 does not prove Ripple support. Inspect both source and actual installed CLI options. Resolve missing evidence with a minimal smoke test.

Known evidence to revalidate: the published Ricursive SGLang adapter at base-model revision b172323ffd63e62de9ce1ba3830dfffe493c7671 rejects quantized weights and its launcher requires BF16 KV. Upstream vLLM inspected at 78aa0f15f7f8d4a4b550503b07069188a6bef10f contains Ripple and Ripple DFlash2 implementations. Neither observation proves our full combination has passed on SM120.

Give SGLang a short, focused search for an already working compatible implementation. If it requires implementing a quantized Ripple adapter, drop it from this ten-hour experiment and document the exact blocker. Do not spend the goal writing that port. If neither engine passes all mandatory requirements, report the closest configuration and explicit unmet requirements; do not silently relax the goal.

## Execution and measurement

Use the existing pod f5dqvqsijhn3ep. Read its current connection details before using stale addresses. Its /workspace data is on an ephemeral container disk. The target and draft downloads completed with file-size checks before goal start. Do not redownload complete weights unnecessarily.

Latest user authorization permits explicit per-pod delegation. Root owns pod A; the assigned pod B agent owns its server lifecycle and GPU scheduling. Subagents are explicitly authorized. Parallelize source research, harness implementation, and analysis; serialize GPU benchmark runs on this single device. Assign nonoverlapping file ownership and integrate reviewed results. Prioritize fast feedback and bounded experiments without weakening correctness.

Suggested time allocation: first hour compatibility and inventory; second hour isolated bring-up and functional/capacity checks; hours 2–4 matched baselines; hour 4–5 profiling and engine selection; hours 5–8 targeted tuning; hour 8–9 a justified kernel improvement or further tuning; final hour held-out validation, stress checks, and handoff. Adjust to evidence under the latest user-authorized flexible schedule.

Benchmark fixed, reproducible tasks for general responses, reasoning, repository coding with executable tests, real tool loops, structured outputs, and long-context retrieval/reasoning. Use a local sandbox tool harness; tools must actually execute and feed results back. Keep client, tokenizer, template, sampling, inputs, tool responses, and output limits matched. Report cold and warm prefix-cache scenarios separately. Keep a held-out validation set.

Measure successful task completion time and success rate, TTFT, first useful tool call, final answer latency, reasoning/final token counts, single-stream decode throughput, aggregate throughput, tail latency, actual draft acceptance, errors, preemptions, and peak memory. Streaming chunks are not tokens. Preserve raw response/usage/stream timing artifacts and metric definitions. Do not infer an engine winner from synthetic throughput alone.

Tune draft length/window, prefill chunking, batching, graph coverage, supported backend dispatch, and caching through controlled hypotheses. Save failures and regressions. Use clean unprofiled runs for timing and separate bounded profiler runs for diagnosis. Prioritize by measured end-to-end time share, potential gain, confidence, and effort. Only develop kernels when a trace identifies a worthwhile bottleneck. Target SM120; SM100/B200 examples are not interchangeable. Validate representative shapes and numerics, then confirm the changed kernel actually executes and improves end-to-end results.

## Artifacts and reporting

Maintain compatibility evidence, baseline manifest, exact commands, environment/version manifest, workload fixtures, normalized experiment records, raw benchmark results, profiler summaries, and the best validated configuration. Maintain the research guide and source index so another agent can revisit pinned original sources.

Distinguish configuration proposals, source inspection, measured results, and estimates. Record everything needed to reproduce a claim. Report meaningful progress, failures, and decisions; avoid repeated unchanged status. Continue authorized work without routine permission questions. Ask only for genuinely missing user-only information or a material change outside the authorized scope.

After completing the accepted experiment sequence, produce a self-contained handoff: achieved requirements, best measured configuration(s), baseline comparison, remaining blockers, billing resources, and next steps. Never mark the technical objective achieved if mandatory validation remains incomplete.

## Current status at initialization

Goal active. The pod was verified idle. Pinned target and draft weights passed SHA256 verification, and the isolated pinned vLLM environment is installed. First startup loaded both models and compiled, then failed because the venv executable directory was absent from PATH and FlashInfer could not discover Ninja. Corrected candidate002 is starting. No serving or performance claim has passed yet. A source-audited SGLang vendor adapter qualifies for one bounded runtime smoke test without a model-support port. See goal-state.json and the Git experiment records for subsequent status.

## Long reasoning priority

Find verifiable tasks that naturally produce long reasoning blocks. Measure output tokens per second within the reasoning block alone, excluding prefill and final answers, using cumulative server token counts and streamed phase boundaries where available. Exclude ambiguous boundary bursts; separately label re-tokenized estimates. Compare speculation enabled and disabled on identical tasks, report natural completion versus truncation, and do not attribute whole-request acceptance counters to a phase without phase-specific evidence.

