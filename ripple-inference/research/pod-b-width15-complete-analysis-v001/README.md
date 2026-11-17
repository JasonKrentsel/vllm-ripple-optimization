# Pod B: width15 against the repeated width7 control

Width15 improves the measured short workloads on this GPU, particularly catalog normalization. Long-context gains are small and affected by output trajectories and pair balance. This report does not select a universal winner or treat memory headroom as a performance score.

Control is `pod-b-fp8-width7-repeat-003`; candidate is the complete `pod-b-fp8-width15-candidate-002`. Both ran on `GPU-24e0b34a-47c3-c754-8cbb-d7e7f8730d6d`. The serving changes are DFlash draft width7 to15 and graph capture coverage from `[1,2,8,16]` to `[1,2,8,16,32]`; environment variables match. The target remains the pinned Red Hat NVFP4 checkpoint and the draft weights remain FP8. In these configurations the draft KV is BF16, distinct from the FP8 target KV.

## Qualified output rates

Primary rates below use cumulative token counts over active output intervals. Reasoning rows isolate the reasoning interior; general and coding rows cover all generated output after the first burst. C2 rates are aggregate across both lanes. Prefill and final-answer time are excluded from reasoning rates. All 11 actual request payloads match byte-for-byte; all 11 reasoning outputs differ, so these are matched-input deployment comparisons, not identical-token replay.

| Workload | Width7 repeat TPS | Width15 TPS | Change |
|---|---:|---:|---:|
| General short C1 | 176.267 | 268.180 | +52.14% |
| General short C2 | 305.243 | 465.662 | +52.55% |
| Reasoning short C1 | 96.193 | 103.005 | +7.08% |
| Coding short C1 | 118.367 | 132.386 | +11.84% |
| Coding short C2, evaluator while-v001 | 212.003 | 247.218 | +16.61% |
| Reasoning 128K-window C2, cold | 89.601 | 94.022 | +4.93% |
| Reasoning 128K-window C2, exact-prompt warm | 150.267 | 151.895 | +1.08% |

The original frozen coding C2 gates fail in **both** runs because lane1 uses a permitted `while` loop. Their original comparison remains `matched_not_qualified`. The separately labeled while-v001 semantic correction reexecutes both lanes under both workers against identical 80-case fixtures and independently rechecks raw usage, payload, cache, memory and overlap evidence. The new inventory covers all 71 currently archived final-code items: 15 speed modules now pass, 52 agentic final files pass, and the four unfinished files from the aborted vLLM003 run remain unsuccessful/incomplete. Exactly two semantic results change, the two corresponding coding C2 lane1 submissions. No original file or gate is rewritten.

Secondary reasoning-interior rates are retained for every general/coding lane in JSON. For example, general C1 rises 173.040 to 257.250 TPS; coding C1 rises 115.712 to 127.503 TPS. These secondary phases do not replace their categories' primary metrics.

## Output balance and long-context interpretation

| C2 workload | Width7 completion tokens | Width15 completion tokens | Width7 both spans / union s | Width15 both spans / union s | Width7 shared-window lane TPS | Width15 shared-window lane TPS |
|---|---|---|---|---|---|---|
| General | 4,878 /4,014 | 5,734 /3,979 | 23.889 /29.075 | 15.529 /20.820 | 162.68 /167.97 | 252.27 /256.32 |
| Coding | 6,448 /5,396 | 5,589 /5,009 | 45.556 /55.782 | 39.156 /42.788 | 108.45 /118.30 | 123.04 /127.59 |
| Cold long reasoning | 4,422 /3,910 | 3,841 /5,021 | 41.492 /91.673 | 52.208 /93.053 | 72.56 /82.48 | 72.54 /79.91 |
| Warm long reasoning | 6,276 /5,578 | 4,386 /4,665 | 72.724 /78.141 | 53.880 /58.751 | 78.35 /75.97 | 80.41 /76.37 |

Shared-window rates use actual cumulative observations strictly inside the common interval, without interpolation. General and coding benefits remain visible in these observed overlapping periods. The cold long pair shows no comparable broad per-lane improvement inside overlap; its aggregate gain must not be described as a 4.93% kernel acceleration. All natural paths differ, and there is one trial per stage, without a confidence interval.

Long reasoning uses two independent prompts of 114,544 and 114,543 tokens with a 16,384-token output reserve inside the 131,072-token window. It is a scheduling task placed after irrelevant background, not distributed archive retrieval. Cold TTFT is nearly unchanged: width7 73.264/35.950 seconds, width15 73.379/35.716. The leading lane's first 512 reasoning window remains roughly 13.3–13.5 TPS while the other request is prefilling. Warm TTFT is below 0.64 seconds for every lane. Each warm replay has 228,864 aggregate device prefix-cache hits; per-lane cached counts are unavailable on these launches, so this does not prove that both individual prefixes were fully retained.

All speculative counters in JSON describe complete requests. For the short reasoning case, accepted/proposed counts change from 4,408/10,745 over 1,535 rounds to 3,998/18,420 over 1,228 rounds. Mean accepted length including the nominal bonus rises 3.872 to 4.256 while the proposal acceptance rate falls 41.0% to 21.7%. These are not reasoning-phase counters or counts of physical batched target forwards.

## Real agentic suites

The frozen reader independently checked 100 HTTP request/response/stream artifacts, initial fixtures/tool schemas, generated feedback chains, repository writes, saved test specifications, memory and cache evidence. Shared initial controls match. Subsequent tool inputs can legitimately differ. Saved correctness remains the original frozen-harness result; final code was additionally evaluated under the same versioned worker. `AGENTIC-SERVER-BINDING.json` ties the recorded controllers to the same model/config manifests used above.

| Suite | Width7 | Width15 | Qualified category output rates |
|---|---:|---:|---|
| C1 overall | 10/12 correct | 10/12 correct | Coding 118.284→145.760 TPS (+23.23%); reasoning 129.780→144.144 (+11.07%) |
| C2 overall | 10/12 correct | 9/12 correct | No category speed comparison qualifies |

Both suites preserve `general_field_projection` and `general_time_order` failures. Width15 C2 additionally exhausts the 8,192-token cap in `reasoning_assignment` with 8,189 reasoning tokens and no final answer; this is truncated/inconclusive, not a demonstrated completed wrong answer. General and overall suites receive no speed ranking.

C1 coding has four completed repair tasks on each run: width7 uses 20 assistant turns and 16 actual tool calls, width15 uses 16 turns and 12 tools. Both C2 runs use 16 coding turns and 12 tools and pass all four coding tasks. However, those coding output spans never overlap with another coding span in the mixed C2 suite; they can overlap with a different category. The frozen same-category overlap gate therefore prevents a C2 coding ranking. Width7 C2 reasoning similarly lacks same-category overlap, and width15 reasoning fails quality through truncation. Raw rates are retained without promoting them into qualified scores.

## Feasibility and provenance

Both runs pass four feature checks and the independently reaudited capacity gate: prompts 128,992/128,991 plus exactly 2,048 generated tokens each, sampled running-request count≥2 inside overlapping decode, and zero observed preemptions. Width7 has 55 such samples, width15 has 64. Final clean-exit guard peaks are 68,684,677,120 and 68,357,521,408 bytes respectively. These fit the 70,000,000,000-byte ceiling on this 96 GB card; portability to the eventual 72 GB card remains untested. No new heldout suite was run in this analysis.

B003's initial `inputs-manifest.json` has an incorrect expanded Git label and is preserved as invalid. The authoritative file is `inputs-manifest.git-correction001.json` (SHA256 `4bc329dcb82fd7fc07a63e6306ac3bba51312d3abf1fb7785e76c743ff4c9659`). All 156 file records are identical; only snapshot/Git/date metadata changes. The correction predates every saved request, and all actual benchmark/controller bindings point to the corrected hash. `qualify_coding_inputs.py` is a separate adapter of the reviewed qualifier that accepts an explicit manifest path and still requires exact hash binding. Three tests prove the corrected file qualifies while the invalid original and implicit default remain rejected. Frozen readers/archives are unchanged.

The agentic headroom fixture recorded on both pods has CRLF bytes with SHA256 `c3c3dcb2a8d266a63af2a97c2deb4242844fc5aff1f1b9073905d7b27d0769c6`; the current Git checkout has LF bytes. `bound-agentic-tasks-headroom.json` reconstructs only those line endings and matches the recorded hash exactly, with equal parsed JSON. Two initial local analyses using the wrong file bytes are preserved as unavailable; the authoritative agentic report is `agentic-bound-inputs/report.json`. This is source binding, not an alteration to tasks or recorded outcomes. Its inherited JSON field labels 015/016 mean control003/candidate002 in this invocation, as shown by its explicit run paths.

The implementation reuses the pinned comparator, strict stream analyzer, cache controller, overlap reader and agentic reader. The authoritative summary is `comparison-002/analysis.json`; original unqualified comparisons and all supplemental coding qualifications are adjacent. Operating-state summaries include only samples inside measured request walls and support no causal thermal claim. No remote or GPU action was performed.

## Reproduction

From the analysis checkout, use the existing `.venv` interpreter. `analyze_complete.py --help` lists explicit control/candidate/server-input/cache-helper paths and requires a fresh output directory. Revalidate new archives first with the frozen `../evaluator-while-v001/revalidate.py`; source pins, task hashes and exact outputs are recorded in this package's manifest. The three adapter tests run with:

```powershell
& .venv/Scripts/python.exe -B -m unittest discover -s ripple-inference/research/pod-b-width15-complete-analysis-v001 -p test_manifest_adapter.py -v
```

The final heldout CLI and full versioned `bench-v3-r3-while` source-closure instructions are in the reviewed [evaluator package](../evaluator-while-v001/README.md). Root has merged that package and owns final inference execution. The final input collector must include the new harness directory explicitly.
