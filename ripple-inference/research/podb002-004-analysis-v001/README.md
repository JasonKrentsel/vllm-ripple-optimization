# B004 merits a scoped profile, not an unconditional default

The combined scheduling configuration improves several measured workloads, but its first cold long-context attempt hits the16384-token cap. An unchanged repeat passes. Retain both outcomes and preserve B002 as the width15 reference. B004 is a promising general/C2 and simultaneous-prefill profile; it is not yet a robust universal default or a held-out-qualified final deployment.

This is **same-pod B002 versus B004**. Both use width15, graph32 coverage, the same target format/FP8 KV, FP8 draft weights and BF16 draft KV. B004 changes `max_num_batched_tokens`1024→2048 and adds `long_prefill_token_threshold:1024`. Environment dictionaries match. All13 compared actual request-file pairs match byte for byte, including both cold outcomes. Every corresponding complete generated message differs, so no identical-output speed claim is available.

| Stage / primary rate |B002 TPS|B004 TPS|Change|Completion tokens B002→B004|
|---|---:|---:|---:|---|
| General C1 output |268.180|271.388|+1.20%|5249→4030|
| General C2 aggregate output |465.662|515.373|+10.68%|5734/3979→4850/4981|
| Short reasoning C1 interior |103.005|109.394|+6.20%|5226→4057|
| Coding C1 output |132.386|134.535|+1.62%|6180→5039|
| Coding C2 aggregate, While-v001 supplemental |247.218|254.035|+2.76%|5589/5009→4989/4615|
| First cold long pair |94.022|**Unqualified**|—|3841/5021→3320/16384|
| Unchanged repeated cold long pair |94.022|146.275|+55.58%|3841/5021→5197/6147|
| Exact replay after passing repeat |151.895|168.522|+10.95%|4386/4665→3881/3672|

The capped first cold pair's raw234.044 aggregate TPS is deliberately excluded from ranking. It has no warm replay because the controller stopped after the failed quality gate. The second cold/replay run uses the same server configuration, prompt bytes, output caps and sampling. Its success does not erase the first attempt, establish a reliable completion probability, or constitute an independent held-out validation. The same B002 cold control is reused in both comparisons and is not two separate control trials.

## How output paths and scheduling affect these rates

General C2's full-lane rates move only274.978/255.648→276.988/261.127 TPS. More balanced natural lengths increase the fraction with both output spans from74.6%→91.8% and shorten the one-lane tail5.249→1.521 seconds. That materially contributes to the larger aggregate gain. The C1 gains are small to moderate and occur on different reasoning trajectories.

| Long condition/run |Lane reasoning TPS|Both-span fraction|One-lane lead / tail seconds|Lane TPS strictly inside common overlap|
|---|---|---:|---|---|
| Cold B002 |72.441 /53.378|56.1%|37.514 /3.330|72.54 /79.91|
| Cold B004 first, capped |75.546 /195.127|51.5%|0.055 /40.596|75.64 /71.64|
| Cold B004 repeat |76.748 /79.287|87.3%|0.063 /9.696|76.78 /74.30|
| Replay B002 |80.382 /78.177|91.7%|0.041 /4.829|80.41 /76.37|
| Replay B004 repeat |86.756 /84.223|97.1%|0.047 /1.238|86.09 /84.32|

The first capped row is descriptive evidence only, never an eligible rate. B004's fair-prefill setting changes when the requests begin emitting: cold B002 TTFT73.379/35.716 seconds becomes64.221/64.564 in the passing repeat. It delays the earlier answer but gets both requests generating close together, removing the37.5-second one-lane lead. This changes the denominator and interference in measured reasoning intervals. The cold aggregate gain cannot be interpreted as a55.58% kernel or steady-state decode improvement. In the shared cold interval one lane improves while the other declines.

Both warm lane rates improve in the passing B004 repeat, with shorter reasoning trajectories and more overlap. This supports a scoped observed warm result, not a repeated or universal benefit. The prompts contain114544/114543 input tokens and16384 output allowance, distinct from the near-full capacity fixture. The unchanged pinned overlap reader uses actual cumulative observations, excludes mixed reasoning boundaries and performs no interpolation.

## Corrected coding evaluator, original failures retained

Both original coding C2 runs fail the old worker on a permitted `while` statement in lane1. The reviewed `While-v001` change adds only `ast.While` to the worker allowlist. The same frozen test fixtures were executed with both old and new workers in isolated subprocesses. The revalidation inventory includes79 saved final-code artifacts under the Pod B results root; all were evaluated,75 pass the corrected final-code semantics and three archived items resolve a While coverage gap. That count includes other retained historical artifacts, not79 new inference trials.

For **each B002 and B004 C2 pair**, the unchanged reviewed qualifier separately verifies source/response binding, all80 tests per generated module, natural completion, strict cumulative usage, request identity, memory, zero observed preemptions, raw cache reset/counters/process continuity and C2 overlap. Both supplemental reports qualify with no errors. The original semantic, strict and cache-stage flags remain false in the archives. Their returncode1 is accepted only as the documented semantic-stage failure after the raw cache mechanics independently pass. No lost metrics, changed controls or capped response is excused. The2.76% coding C2 comparison is labeled supplemental under the same evaluator, not silently promoted through the original failed reports.

## Capacity, caps, agentic limits and memory

The saved strict capacity audit is independently recomputed for both runs and exactly matches its original report. Both have128992/128991 prompt tokens plus2048 forced generated tokens, two observed running requests during overlapping output intervals and zero measured preemptions. B002 has64 correlated running samples; B004 has77. Capacity's forced2048 output caps are intentional resource tests, not natural quality evidence.

An exhaustive `response.json` inventory retains every `finish_reason:"length"` response in these two archives:

- B002: two intentional capacity caps and one **8192-token agentic C2 reasoning-assignment cap**.
- B004: two intentional capacity caps and the **16384-token first cold lane1 cap**.

There are no additional recorded length finishes in either archive. A cap is inconclusive even if its raw rate is high. Other semantic failures remain failures rather than being reclassified as caps.

Original agentic task success is B00210/12 C1 and9/12 C2, versus B00410/12 C1 and10/12 C2. Neither suite passes in full. The While final-code replay does not replay a tool trajectory or repair text-task failures, incomplete turn coverage or missing final answers; these counts are unchanged. No successful final-agentic or held-out claim follows from this report.

Full-run guard peaks are **68,357,521,408 bytes** for B002 and **68,831,477,760 bytes** for B004, below70,000,000,000. Independently scanned whole-run maxima match saved guard states. Memory remains a pass/fail constraint, not a speed score. Sampled evidence cannot rule out shorter peaks or prove the eventual72GB hardware's reliability/performance.

Both successful replay histories pass independent raw warm-counter transitions, idle/process-continuity checks and exact cold/warm payload identity. Per-lane cached-token proof remains unavailable; positive aggregate prefix hits are not complete per-lane cache proof. Failed first cold evidence remains separate. Whole-request speculative counters are retained but never assigned to the reasoning phase.

## Evidence and reproduction

`analysis.json` and `compare-*.json` use the same pinned comparator, strict stream analyzer and overlap reader as previous same-pod reports. Every compared raw stream passes strict accounting even where semantic qualification fails. `supplement.json` contains replay/capacity recomputation and exhaustive cap inventory. `coding-c2-B002-vnext.json` and `coding-c2-B004-vnext.json` contain equal supplemental qualification; `revalidation/` preserves both-worker results, exact code/specification hashes and platform/resource limits. Original archives are read-only and unchanged.

The scoped analyzer can be reproduced through the existing uv CPU environment with `--a`/`--b` set to the two run roots and `--cache-helper` pointing to the exact deployed cache helper bytes. The reviewed `revalidate.py` takes the **results parent directory containing named run folders**, not each run as a separate root. `qualify_coding.py` takes the corresponding coding C2 stage and that fresh revalidation JSON. Use fresh output paths. Source hashes and local artifacts are indexed in `MANIFEST.json`.

No GPU or endpoint calls were made. The only generated-code execution was the explicitly versioned offline worker revalidation in isolated child processes. Windows parent timeouts were retained; Linux RLIMIT behavior was not newly tested on this host. This report supports further targeted validation of the combined profile, with the first long cap and original task failures still visible.
