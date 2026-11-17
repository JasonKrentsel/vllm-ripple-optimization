# vLLM Ripple inference optimization

Private working derivative of vLLM at **`2deea9af98f5d26334fa98cde44df2db4a09ba72`**, the source revision of the deployed `0.34.0rc1.dev643+g2deea9af9` wheel. The original upstream README is preserved as `README.upstream.md`. No vLLM core or custom GPU kernel patches have been deployed so far; added deployment, benchmark, research and experimental plugin files live in [`ripple-inference/`](ripple-inference/).

**Status: resumed by the owner on 2026-11-17 at 05:50 UTC.** Pod A is completing controlled comparisons. Pod B has finished its matched experiments and is stopped after verified local backups and private-repository checkpoints. The current phase extends general and coding measurements to meaningful 4K/32K/64K/114K inputs, checks capped-case stability, and validates a persistent final service. The owner subsequently requested flexible scheduling: complete the comparisons and validation without rushing promotion to meet an internal cutoff. Final held-out tests remain pending. This repository preserves failures and unfinished work; the optimization goal is not complete.

**Best measured short-output candidate: FP8 draft weights, width15, graph sizes `[1,2,8,16,32]`, native draft attention with BF16 KV.** Target KV remains FP8. The [pinned configuration](ripple-inference/configs/pod-b-fp8-width15-candidate-002.json) passes four feature probes and strict concurrent 128K capacity, with a whole-run sampled peak of **68,357,521,408 bytes**. The comparison below uses the repeated width7 control on the same pod; all actual request payloads match.

| Qualified workload | Width7 output TPS | Width15 output TPS | Change |
|---|---:|---:|---:|
| General C1 | 176.27 | 268.18 | +52.1% |
| General C2 aggregate | 305.24 | 465.66 | +52.6% |
| Reasoning C1, reasoning block only | 96.19 | 103.01 | +7.1% |
| Coding C1 | 118.37 | 132.39 | +11.8% |
| Coding C2 aggregate, corrected evaluator | 212.00 | 247.22 | +16.6% |

See the [complete independent comparison](ripple-inference/research/pod-b-width15-complete-analysis-v001/README.md), [same-pod A replication](ripple-inference/research/023-width15-poda-analysis-v001/README.md), and [raw candidate evidence](ripple-inference/results/pod-b-fp8-width15-candidate-002/). The permitted `while` correction revalidates both configurations equally and preserves original failed gates. General and coding figures include reasoning and final output; only the reasoning row isolates that block.

This is a scoped candidate, not a universal replacement for reference016. Generated trajectories differ. Long aggregate gains are small or driven by changed output overlap, and individual long reasoning rates do not consistently improve. Real-agentic suites remain 10/12 at C1 and 9/12 at C2: two general tasks fail, and one C2 reasoning task exhausts its8192-token cap. A separate pod A coding C1 run also caps. Final held-out validation and an unattended final service remain pending. Wider drafting and graph coverage are a combined deployment change, not an isolated kernel speedup.

## Goal and hardware

Maximize measured output tokens per second for general responses, coding and long natural reasoning, at concurrency one and two. GPU memory is a pass/fail constraint, not the optimization score. Required capabilities: FP8 target KV, accelerating speculative decoding, JSON-schema output, tool calling, streaming, multi-turn reasoning, and two simultaneous independent requests with **131,072 total tokens each** (input plus output).

The initial measurements used one RTX PRO 6000 Blackwell Server Edition, SM120, with total device usage below **70,000,000,000 bytes**. The intended deployment is a future 72 GB card. Capacity and speed on that actual card remain untested. See the [full goal](ripple-inference/GOAL.md) and [current state](ripple-inference/goal-state.json).

## Exact models and environment

| Component | Pinned identity |
|---|---|
| Target | `RedHatAI/Ripple-65B-Preview-NVFP4@b23d6f294102d2266a77f166bd0a35574579810b` |
| DFlash2 draft | `ricursiveAI/Ripple-65B-Preview-DFlash2@35609b3be3dd08a822b3ba1257c1ea5dd6f87632` |
| vLLM wheel SHA256 | `8e4e78e2a16b790ac7d7a966cc43184b46f1ddccd153c9c4815a9ecf10c4d73b` |
| Container | `runpod/pytorch@sha256:0e4233027c75e504110202dfd5c5ccc0b315826d9c5cb808738982dffcfda2ec` |
| Measured host driver | `595.91.07` |

The target retains Red Hat's mixed NVFP4 MLP / FP8 attention-projection checkpoint. Target KV is FP8 E4M3; supplied calibrated KV scales were absent, and the recorded implementation defaults to scales of 1.0. Full model-file hashes, package hashes and provenance are in [`environment/`](ripple-inference/environment/). A source build from this tree is not automatically equivalent to the tested wheel; restore the hashed wheel lock for reproduction.

## Best measured configuration and preserved baseline

**Current tuning default: FP8 draft run016**, [`candidate-vllm-draft-fp8-matrix-016.json`](ripple-inference/configs/candidate-vllm-draft-fp8-matrix-016.json), selected by the owner after the matched comparisons. It uses DFlash with seven draft tokens, online `fp8_per_channel` draft weights, BF16 draft KV, FP8 target KV, max length131072, max sequences2, prefill chunk1024, prefix caching, hybrid KV management and graph capture sizes `[1,2,8,16]`. Target kernels remain the tested CUTLASS paths. The FP8 draft is produced by the pinned conversion implementation from the pinned BF16 draft checkpoint; it is not a different unpinned model. All eight speed groups, ordinary feature probes, strict simultaneous near128K capacity and the cold/warm replay passed. Final sampled whole-run peak: **68,529,422,336 bytes**.

Matched run015/016 single-request cases used identical requests and produced identical reasoning/final text: general162.22→171.60 tokens/sec (+5.78%), code109.82→114.88 (+4.61%), reasoning93.15→96.65 (+3.76%). The earlier run012 observation was97.12 versus93.24 on the same scheduling task. Clean real tool-loop comparisons show qualifying code-category gains of6.56% at C1 and10.75% aggregate at C2, and reasoning-category gains of5.12%/2.06%. All four agentic suites retain10/12 successes: the same two general tasks fail, so no whole-suite speed ranking is claimed. Some finite C2 matrix aggregates regress when generated answer lengths and solo tails change; this is not a universal FP8 speedup claim. See the [full matrix](ripple-inference/research/agentic015016-analysis-v001/FULL-MATRIX-015-016.md) and [agentic report](ripple-inference/research/agentic015016-analysis-v001/AGENTIC-015-016.md). Final held-out validation remains pending.

**Broader-tested baseline: run015**, [`baseline-vllm-matrix-015.json`](ripple-inference/configs/baseline-vllm-matrix-015.json), retains BF16 draft weights. Latest sampled whole-run peak: **68,724,457,472 bytes**. Two distinct prompts of 128992 and 128991 tokens each generated 2048 tokens with simultaneous decoding and zero measured preemptions. This is a capacity test, not a held-out long-context quality pass.

| Successful short-context baseline workload | One request, output tokens/sec | Two requests, aggregate tokens/sec |
|---|---:|---:|
| General | 162.2 | 287.8 |
| Code | 109.8 | 219.5 |
| Reasoning block only | 93.1 | 153.3 |

These are individual fixed-task measurements, not universal workload averages. At about 114.5K input tokens per request, two reasoning streams measured 76.2 and 55.0 tokens/sec (102.6 aggregate); one request's prefill interferes with the other's decode. Some general agentic tasks still fail, and a harder reasoning case hit its output cap. Failed and capped runs remain in the evidence.

The speculation-disabled control measured **29.40 reasoning tokens/sec**, versus **93.24 with DFlash**, or **3.17x** on one correctly completed task. Phase accounting excludes prefill and final answers. Whole-request acceptance statistics are not presented as reasoning-only statistics. See [the control comparison](ripple-inference/research/REASONING-VLLM005-006.md), [FP8 draft comparison](ripple-inference/research/DRAFT-FP8-005-012.md) and [experiment overview](ripple-inference/README.md).

## Rebuild and run

Follow [REBUILD-FROM-GIT.md](ripple-inference/reproducibility/materialize-inputs-v001/REBUILD-FROM-GIT.md). It verifies and materializes historical input bytes into a fresh isolated `/workspace/ripple-opt` directory, preserving differences that Git newline normalization can change. Use run016's `replay001` snapshot for the FP8 draft reference or run015's `matrix003` snapshot for the BF16 control, **plus the guide's hash-verified missing-README repair**: those older archives omit files required by the benchmark source preflight despite being labeled complete. The [snapshot closure audit](ripple-inference/research/snapshot-closure-v001/README.md) records the omissions and collector fix. Never modify the original TAR or overwrite an existing deployment to satisfy the fresh-directory requirement.

Restore the exact package lock and model hashes, supply a newly generated private API key, then use the recorded `serve_guarded.py` configuration. The launcher monitors whole-GPU memory and stops an over-budget run; sampled monitoring is not an allocation-level hard cap. The `.655` memory fraction is specific to the measured GPU: use [the audited portability guide and calculator](ripple-inference/research/72gb-portability-v001/README.md) to derive a fraction for a different device. Experiment configs have finite runtime limits and private loopback binding; they are not unattended production service definitions.

A fresh environment restored all 199 hashed wheel dependencies, and cold-cache GPU serving passed features, concurrent capacity and natural reasoning in run014. See [cold rebuild evidence](ripple-inference/research/COLD-REBUILD-014.md). Weights, container images and wheels remain required external artifacts; this Git repository alone cannot reproduce their bytes if every upstream/archive disappears.

## Added files and evidence

- `configs/`: immutable launch configurations, accepted and rejected candidates.
- `environment/`: package/model locks, source pins, image and runtime provenance.
- `scripts/`: guarded launch, restore, verification, owned-process stop and input snapshots.
- `results/`: raw streams, counters, sampled memory, summaries and exact input archives.
- `bench*`, `speed-bench/`, `matrix-plan-*`, `cache-control-*`: correctness oracles, real tool loops, phase-aware speed measurement and controlled cache resets.
- `plugins/`: experimental reasoning/JSON parser; separate from baseline speed tuning.
- `compatibility/`: SGLang adapter checks and prepared candidates; source support is distinguished from runtime evidence.
- `research/`: profiler analysis, source index and measured experiment decisions.
- `reproducibility/`: verified historical input materializer.

Original experiment commits are preserved in this repository's ancestry and the `experiment-history` branch. Upstream source is pinned at `upstream-tested`; this is a private independent derivative, not a public GitHub fork. Inherited GitHub Actions are disabled.

Large dependency archives and profiler traces are saved on the owner's computer in sibling `outputs/dependency-archives/` and `outputs/profiler-artifacts/` directories and are excluded from Git. Model weights remain on the pod and are restorable from pinned sources; they are not copied into Git. Credentials and private keys are excluded.

## Checkpoint policy

During authorized active work, save code/configuration and results after every completed experiment and at least every 30 minutes when new artifacts exist; commit and push after checking for secrets and oversized artifacts. Preserve failures, source commits, exact runtime inputs and raw evidence. Do not commit secrets, wheels, weights or large profiler binaries. No timer resumes optimization while paused. Use `scripts/checkpoint.ps1` to commit and push reviewed changes from this local repository. The owner explicitly relaxed the original schedule so the accepted comparisons and validation can finish; stop or pause when requested. Each pod has one experiment owner; see [branch and promotion rules](RIPPLE-WORKFLOW.md).

