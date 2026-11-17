# Pod B speculation experiments

Exclusive experiment owner: reference_guide. Pod `3r67e0gprvh2ct`; branch `experiment/pod-b-speculation`. Root owns account provisioning and main integration. The original07:09:59UTC deadline became a historical planning reference after the user explicitly relaxed the schedule. No Pod A traffic or filesystem access is needed.

Current status: all approved B005/B006 context, output-headroom and utility-code comparisons are complete; both owned GPU servers are stopped. Root stopped the pod after verifying backups; Runpod readback was EXITED with no mounts. It was stopped, not deleted. The provisional deployment/rebuild route is [DEPLOYMENT-HANDOFF-DRAFT.md](DEPLOYMENT-HANDOFF-DRAFT.md); final Pod A selection and held-out validation remain pending. Final reports are [CONTEXT-005.md](CONTEXT-005.md) and [CONTEXT-006.md](CONTEXT-006.md); exact operational status is [CURRENT-STATUS.json](CURRENT-STATUS.json). Independent paired and uniformly versioned evaluator supplements determine final workload claims. All original caps and failures remain unchanged.

Full stopped archives contain764 files for B005 and762 for B006, with per-member SHA256 verification. The final generated-cache backup contains2325 verified files and is retained locally outsideGit;33 small autotune files plus their archive and inventory are versioned here. Exact image, hardware/toolchain inventory,199-package metadata verification, model manifests, input snapshots and startup/server logs are preserved.

The sections below retain earlier experiment history. Completed width7 repeat and combined-prefill results are in [REPEAT-003.md](REPEAT-003.md) and [COMBINED-004.md](COMBINED-004.md); earlier pending statements describe their checkpoint time, not current unfinished work.

Live inventory: RTX PRO6000 Blackwell Server Edition, SM120, GPU UUID `GPU-24e0b34a-47c3-c754-8cbb-d7e7f8730d6d`, driver595.112.07, power limit600W. CUDA usable total101,975,851,008 bytes; NVML total102,641,958,912 bytes. Image is `runpod/pytorch@sha256:0e4233027c75e504110202dfd5c5ccc0b315826d9c5cb808738982dffcfda2ec`. Hardware/driver differences prohibit ranking configurations by raw cross-pod TPS.

Bootstrap uses the existing hashed199-package lock, pinned uv0.13.4, Python3.12.3 and CUDA13.2 toolchain. Four disjoint model-manifest shards download the exact19 model files, preserving the recorded target/draft revisions and SHA256. Environment metadata verification uses the original normalized-text hash semantics and requires199 exact packages. No dependency resolution or unpinned model download occurs. Package restore is online with required hashes; the previously archived offline wheelhouse remains the rebuild fallback. GPU serving is a separate gate.

The complete156-file candidate016 replay snapshot is verified and materialized into a new staging root, then copied only to absent paths under `/workspace/ripple-opt`. This preserves historical deployed line endings and all prepared matrix003 fixtures. New run configurations and input snapshots are separately frozen.

`pod-b-fp8-width7-control-001` retains candidate016 serving arguments. The only initial operational changes are a new run ID and a1800-second first-start timeout for fresh compilation caches. It uses the FP8 online per-channel draft, BF16 draft KV, FP8 target KV, 131072 total context and C2. It establishes a same-machine control.

`pod-b-fp8-width15-candidate-002` changes draft width7→15 and adds32 to graph capture sizes; all other serving settings stay fixed. First compare identical prepared general C1/C2 and natural scheduling C1 under the existing cache-reset policy. Retain failures/capped outputs. Required probes include tools/schema/reasoning/streaming and independent near128K C2 capacity below70,000,000,000 bytes. Expand winning comparisons and repeat controls before any promotion; combine with Pod A changes only after an independent combined validation.

Both runs use the existing sampled whole-device guard, private loopback API and fresh private API key. The memory flag is not proof of a hard allocation cap. Secrets, weights, wheels and raw profiler binaries stay outside Git. Exact bootstrap, hardware, inputs and results are archived on this branch; root reviews evidence before merging into main.

## First matched short-workload evidence

The width-7 control and width-15 candidate passed all four feature probes and the exact independent C2 capacity fixture (128,992/128,991 prompt tokens plus 2,048 forced output tokens each). Both have overlapping decode with correlated two-running samples and zero measured preemptions. Width 15's partial checkpoint peaked at 67,776,610,304 bytes, below the 70,000,000,000-byte ceiling.

| Same-Pod-B frozen group | Width 7 | Width 15 | Observed change |
|---|---:|---:|---:|
| General short C1, output tokens/s |176.040|268.180|+52.3%|
| General short C2, aggregate output tokens/s |306.002|465.662|+52.2%|
| Natural scheduling C1, reasoning tokens/s |96.229|103.005|+7.0%|

All three groups passed exact-answer/oracle, natural-completion, strict stream, cache and memory gates. These are one paired trial per group; output lengths can differ. The general/code definition counts output after the first burst, while reasoning counts only interior reasoning intervals. This is promising short-workload evidence, not a complete winner claim: coding and long-context speed are not yet compared here. Hardware/driver differences still prohibit ranking against Pod A's raw rates.

`results/pod-b-fp8-width15-candidate-002-partial-short` is explicitly a partial checkpoint taken before long-context timing while the server remained ready. The complete stopped control is under `results/pod-b-fp8-width7-control-001`. Exact-source README supplements repair the historical input archive's Markdown omission without changing old TARs or bypassing package hashes; see [CONTROL-001.md](CONTROL-001.md).

The complete stopped width-15 candidate is now separately preserved under `results/pod-b-fp8-width15-candidate-002`. Its final lifetime peak was **68,357,521,408 bytes**. Long128K cold and exact-prompt replay passed, with primary aggregate reasoning rates94.022 and151.895 tokens/s respectively; a same-Pod-B width7 long control is still pending. Replay recorded positive aggregate device hits; per-lane cached-token counts remain unavailable.

Coding C1 passed. Coding C2 remains unqualified under the frozen evaluator because one output used a `while` loop rejected by its syntax gate; this does not by itself establish a semantically wrong implementation. No validator was changed. Real agentic tuning scored10/12 at C1 and9/12 at C2. Both failed `general_field_projection` and `general_time_order`; C2 additionally failed `reasoning_assignment`. Neither whole suite nor the C2 reasoning category receives a speed ranking. These limitations rule out a universal width15 winner claim despite the strong general short-task gains. A matching width7 repeat is in progress.
