# Pod B width 15: qualified short-stage gains, partial archive

The three matched short stages pass independent input, strict-stream, cache and sampled-memory checks. General output throughput improves about **52%**, with a smaller **7%** reasoning improvement. This compares two runs on the same recorded pod-B GPU. It does not rank pod B against pod A or establish a universal configuration winner.

The candidate changes DFlash speculative width **7→15** and extends CUDA graph capture sizes **[1,2,8,16]→[1,2,8,16,32]**; its environment is otherwise identical. Label this the width-15 configuration with graph coverage, rather than an isolated width-only causal experiment. All four corresponding actual request files match exactly. All reasoning outputs differ; the three general final-answer texts match, while the reasoning task returns a different valid answer witness.

| Stage | Width 7 primary TPS | Width 15 primary TPS | Change | Completion tokens width 7 → 15 |
|---|---:|---:|---:|---|
| General C1 | 176.040 | 268.180 | +52.34% | 4433 → 5249 |
| General C2 aggregate | 306.002 | 465.662 | +52.18% | 4902/6034 → 5734/3979 |
| Reasoning C1 | 96.229 | 103.005 | +7.04% | 5943 → 5226 |

General primary TPS uses cumulative output-count deltas after the first burst, including reasoning and final output. Reasoning uses the conservative interior block. C2 uses the union of active output intervals, rather than summed lane rates or whole task wall time. All cases finish naturally and pass saved frozen-harness correctness checks. These are one trial each; changed natural trajectories and absent repetition-based uncertainty remain limitations.

The improvement is not just a more balanced C2 tail. General C2 full lane rates increase **173.46/168.86→274.98/255.65 TPS** even though the both-span fraction falls **79.1%→74.6%**. Strictly inside mutual overlap, actual observed rates rise **173.70/165.99→252.27/256.32 TPS**. These finite windows exclude ambiguous boundaries and use no interpolation; they are not steady-state or isolated kernel measurements.

Early-window gains are smaller or different: general C1 first-512 TPS is **144.33→170.04**; general C2 lanes **144.25/143.52→182.63/189.68**; reasoning C1 **99.29→120.80**. The first 512 generated tokens are not identical outputs simply because inputs match. Secondary reasoning-only general C1 rises **172.80→257.25 TPS**; C2 lanes rise **170.70/165.97→265.55/240.08**. These remain separately labeled phases and do not replace general primary scoring.

## Accepted output per request-round rises while percentage falls

| Stage / lane | Accepted / proposed / rounds, width 7 | Accepted / proposed / rounds, width 15 | Mean accepted length including nominal bonus, 7 → 15 |
|---|---|---|---:|
| General C1 | 3805 / 4389 / 627 | 4772 / 7140 / 476 | 7.069 → 11.025 |
| General C2 lane 0 | 4203 / 4886 / 698 | 5235 / 7485 / 499 | 7.021 → 11.491 |
| General C2 lane 1 | 5150 / 6181 / 883 | 3607 / 5565 / 371 | 6.832 → 10.722 |
| Reasoning C1 | 4408 / 10745 / 1535 | 3998 / 18420 / 1228 | 3.872 → 4.256 |

Verified counts equal proposed counts in these recorded requests. General C1 draft acceptance percentage drops **86.69%→66.83%**, yet more drafts are accepted per verification round because the proposal is wider. Reasoning acceptance percentage drops **41.02%→21.70%**, with a much smaller accepted-length increase. This is consistent with the category difference in observed gains; it is not a phase-specific or kernel-level causal measurement. All counters are whole-request counts. Summed concurrent request-rounds are not physical batched target-forward calls.

## Feasibility, partial state and preserved failure

Both configurations pass four saved feature checks and independently reproduced near-full capacity audits with **128,992/128,991 prompt tokens plus 2,048 generated tokens each**. Width 7 has **14.396339 seconds overlap / 54 running-at-least-two samples**; width 15 has **16.909884 seconds / 64 samples**. Both show zero measured preemptions. Forced-length capacity is not natural long-context quality.

The control has normal exit and final guarded peak **67,760,488,448 bytes**. The width-15 archive is explicitly **partial**, with its server still `ready` and no exit code; guarded peak at that checkpoint is **67,776,610,304 bytes**. Do not present it as the candidate's eventual full-run maximum. All observed samples are below the 70,000,000,000-byte constraint. The same GPU UUID is recorded by both controllers; request-wall operating-state evidence has the same 600 W limit, 12,481 MHz memory clock and 2,422 MHz median SM clock. Temperatures differ; no thermal-cause claim is inferred.

The first control controller ran passing smoke/capacity checks, then its three speed-stage preflights failed because `matrix-plan-003/README.md` was missing. Those failed speed-stage attempts issued no inference requests. Their logs and failed controller summary remain archived. Retry 002 supplies the missing package file, retains hashes linking the existing smoke/capacity evidence, and passes the three stages. This operational failure was neither erased nor treated as model-quality evidence.

All observed speed groups have confirmed cold-cache reset, complete required counter coverage and strict raw-stream bindings. Missing planned groups remain visible in the generic report. This checkpoint contains no long natural-quality result, coding benchmark, full agentic suite or held-out result. Later candidate evidence must be analyzed from a new archive; it must not silently replace this partial checkpoint or inherit an automatic promotion decision.

`matrix-report/` is the unchanged reviewed report. `analysis.json` adds exact input/output hashes, common-overlap windows, acceptance counts, both capacity reaudits, partial-state qualification and preserved retry provenance. Quality uses saved harness outcomes; no generated code, oracle, model or endpoint was executed during this review.

```powershell
.venv/Scripts/python.exe -B ripple-inference/research/pod-b-width15-partial-analysis-v001/analyze_partial.py --control ../pod-b-speculation/ripple-inference/results/pod-b-fp8-width7-control-001 --candidate ../pod-b-speculation/ripple-inference/results/pod-b-fp8-width15-candidate-002-partial-short --cache-helper ../../benchmark/cache-control-v002/run_cold_stage.py
```
