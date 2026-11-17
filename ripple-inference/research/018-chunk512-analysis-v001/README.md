# Chunk 512 does not justify changing the default

Keep the 016 configuration as the reference. Candidate 018 changes only `--max-num-batched-tokens` from 1024 to 512; its command length and environment are otherwise identical. It passes the observed feature and speed-stage checks under the memory limit, but it has no separate strict near-full dual-128K capacity run. These measurements do not establish full candidate qualification.

| Matched stage | 016 reasoning TPS | 018 reasoning TPS | Change | Completion tokens 016 → 018 |
|---|---:|---:|---:|---|
| Short, C1 | 96.652 | 97.504 | +0.88% | 5226 → 5226 |
| Cold long pair, C2 aggregate | 84.202 | 77.156 | −8.37% | 6563/2761 → 3523/3200 |
| Exact-prompt warm replay, C2 aggregate | 143.950 | 142.954 | −0.69% | 7024/4947 → 3010/3415 |

All five corresponding actual request files match byte for byte. Short C1 reasoning and final text also match exactly. All four long-pair reasoning outputs differ; only warm lane 0 has the same final answer bytes. All answers pass the saved frozen-harness oracle and finish naturally. The pinned comparator, independently rebound strict raw-stream reports, memory gates and cache evidence pass for these observed stages. This is one trial per condition, without an uncertainty estimate; the sub-1% short gain is insufficient evidence for promotion.

## Scheduling and output-length effects

The first-emitting cold lane changes: 016 emits lane 1 first (35.766 seconds versus lane 0 at 73.047), while 018 emits lane 0 first (40.295 versus lane 1 at 84.020). The often-useful leading-request first-512 comparison, 13.440→23.983 TPS, therefore compares different lane inputs and different generated trajectories. It is a scheduling observation, not a matched same-lane decode speedup. Same-lane first-512 rates are 73.820→23.983 for lane 0 and 13.440→74.853 for lane 1.

Reasoning-phase intervals can include stalls while the other long request is prefilling. Removing each request's own prefill from its denominator does not remove interference from the other request. The raw counters establish elapsed output rates, not isolated GPU kernel timing.

| Condition / run | Both reasoning spans / active union, seconds | Overlap fraction | Leading / trailing one-span seconds | Lane rates strictly inside mutual overlap |
|---|---:|---:|---:|---|
| Cold 016 | 27.639 / 109.439 | 25.3% | 37.117 / 44.683 | 72.87 / 82.47 |
| Cold 018 | 32.605 / 85.632 | 38.1% | 43.637 / 9.390 | 81.31 / 71.70 |
| Warm 016 | 61.161 / 82.341 | 74.3% | 0.030 / 21.150 | 81.99 / 79.95 |
| Warm 018 | 37.059 / 44.210 | 83.8% | 0.031 / 7.120 | 79.79 / 70.24 |

Mutual-overlap rates use actual cumulative observations strictly inside the common interval, with boundary exclusion and no interpolation. They are descriptive finite-request windows. Warm full-lane rates fall from 84.575/79.936 to 79.873/76.001 TPS; a more balanced pair and shorter trailing period make the aggregate decline smaller. The outputs are much shorter, so total elapsed time alone would obscure the output-speed result. These facts do not establish a kernel cause.

Short C1 uses 5,171 measured interior tokens in both runs. Whole-request verification rounds change 1,341→1,334; accepted draft tokens 3,885→3,892; proposed and verified tokens 9,387→9,338. These counts describe entire requests. They are not reasoning-phase acceptance measurements or a speculation-on/off speedup.

## Evidence and limits

Both replay runs preserve their distinct cold/warm labels, confirmed nonforcing reset, consecutive counter coverage/monotonicity, process continuity and exact cold→warm payload identity. Positive aggregate prefix hits do not establish that both lanes were individually fully cached; their per-lane cached-token details remain unavailable. Warm TTFT stays approximately 0.61–0.62 seconds.

018's final guard peak is **68,103,766,016 bytes**, below 70,000,000,000. This is a feasibility gate, not a speed score. Operating-state observations are restricted to measured request walls: both runs use a 600 W power limit and 12,481 MHz memory clock. Warm median SM clocks match at 2,407 MHz; short medians match at 2,422 MHz. Cold median SM clocks differ slightly (2,400 versus 2,377 MHz), and request temperatures/history differ. These sparse observations neither explain nor remove the timing differences.

The long prompts contain 114,544/114,543 input tokens with a 16,384-token allowance; natural outputs stop well below the full 131,072-token boundary. Correct concurrent long requests therefore do not substitute for the separate near-full capacity stress gate. There is no held-out quality claim, repeatability claim, cross-pod ranking, or recommendation to promote 018.

`analysis.json` retains request/output hashes, strict/cache bindings, whole-request speculation, operating-state samples and common-overlap analysis. `compare-short`, `compare-cold`, and `compare-warm` preserve the unchanged pinned comparator's reports and per-window CSVs. No model reasoning text is printed by this summary. Quality uses saved harness validation; no generated code or oracle was rerun by this analysis.

## Reproduce the offline analysis

Use the worktree's CPU-only virtual environment. The helper argument must point to the original deployed byte version; Git-normalized copies with a different hash are rejected. The root-owned 018 archive remains read-only.

```powershell
.venv/Scripts/python.exe -B ripple-inference/research/018-chunk512-analysis-v001/analyze_018.py --a ripple-inference/results/candidate-vllm-draft-fp8-matrix-016 --b ../pod-a-prefill/ripple-inference/results/candidate-vllm-fp8-chunk512-018 --cache-helper ../../benchmark/cache-control-v002/run_cold_stage.py
```

The script reuses pinned strict, overlap, replay and cache helpers. The three comparison directories were produced with `speed-compare-v002/compare_speed.py`, the two recorded `inputs-manifest.json` files and the common `environment/models.lock.json`. No GPU, endpoint, server-lifecycle or root-branch mutation occurs.
