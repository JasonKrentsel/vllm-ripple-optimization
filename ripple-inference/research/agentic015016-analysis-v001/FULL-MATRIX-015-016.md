# Full cold matrix 015 versus 016

All eight main comparisons pass the saved controls, quality, strict usage and sampled-memory gates. **FP8 draft 016 is not a universal speed winner.** All actual request-file bytes match by lane. The three c1 outputs are byte-identical; most c2 reasoning trajectories differ.

| Stage |015 aggregate TPS|016 aggregate TPS|Change|Lane TPS change|Output completion tokens 015 → 016|
|---|---:|---:|---:|---|---|
|coding-short-c1|109.818|114.880|+4.61%|+4.61%|6180→6180|
|coding-short-c2|219.548|202.583|-7.73%|+5.64%/+2.15%|5961→5287; 6299→6984|
|reasoning-128k-c2|102.631|84.278|-17.88%|+18.19%/-23.93%|5340→6563; 5713→2761|
|reasoning-32k-c2|148.721|143.893|-3.25%|+4.36%/-0.51%|4803→4517; 5796→3312|
|reasoning-short-c2|153.251|157.359|+2.68%|+7.82%/+6.41%|5234→5912; 3678→3678|
|general-short-c1|162.215|171.597|+5.78%|+5.78%|5249→5249|
|general-short-c2|287.799|334.168|+16.11%|+4.29%/+6.91%|6307→4980; 4683→5029|
|reasoning-short-c1|93.148|96.652|+3.76%|+3.76%|5226→5226|

Coding c2 regresses in aggregate despite faster observed lane rates. Its unequal natural output lengths change overlap and the remaining single-stream tail. The 32K and 128K reasoning aggregates also regress, with different output trajectories; 128K lane 1 itself slows. These are observed workload results, not isolated proof that FP8 draft kernels cause each difference. No repetitions-based uncertainty estimate is available. Memory remains a gate rather than a score.

The historical general 4096-token cap remains in the full inventory. Nested replay rows are deliberately unmatched with main matrix stages: the generic matrix reporter cannot discover the replay helper's different strict/cache layout. Its unqualified flags on those nested rows mean missing adapter coverage, not failed runtime quality. The separate reviewed helper reports success, and both strict reports are independently rebound to current raw artifact hashes here.

## Separate 128K cold → exact replay

The repeated cold 016 pair reproduces the original 016 actual request and output-text bytes for both lanes. Cold repeat aggregate reasoning TPS is 84.202; exact replay is 143.950, but replay outputs change from 6563/2761 to 7024/4947 tokens. Therefore this is a cache-condition/workload observation rather than an isolated same-output decode speedup.

Cold repeat first-output times are 73.047/35.766 seconds; replay is 0.611/0.615 seconds. Replay reasoning interior rates are 84.575/79.936 TPS. Aggregate device-prefix hits increase 228864 for 229087 queried tokens. Both per-lane cached-token counts remain unavailable; the group counter does not establish complete retention for each prefix. Both stages pass natural correctness, strict usage, c2 overlap and sampled memory. The cold/replay labels stay distinct; no cache-label mismatch was hidden to obtain a ratio.

All speculative acceptance counters remain whole-request only. Exact prompt/output hashes, lengths, strict bindings and all labeled replay counter deltas are retained in the companion JSON. No model reasoning text is reproduced.
