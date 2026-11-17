# Width-7 repeat and full matched coverage

The identical width-7 repeat003 passed all four feature probes and the strict independent C2 capacity fixture. Short rates were stable against control001: general C1 176.267 versus176.040 tokens/s; general C2 305.243 versus306.002 aggregate tokens/s; scheduling reasoning C1 96.193 versus96.229 reasoning tokens/s. Its final sampled whole-device peak was68,684,677,120 bytes, and it stopped cleanly before candidate004.

| Matched long128K state | Width7 repeat003 | Width15 candidate002 | Observed change |
|---|---:|---:|---:|
| Cold pair, aggregate reasoning tokens/s |89.601|94.022|+4.93%|
| Exact-prompt replay, aggregate reasoning tokens/s |150.267|151.895|+1.08%|

Both long pairs completed naturally with passing independent answer, stream, memory, cache and exact-payload gates. Replay recorded aggregate device-prefix hits; per-lane cached-token counts are unavailable. These are single paired observations, and output lengths differ. Neither result is a cross-pod comparison.

Both widths passed coding C1. Both original coding C2 gates remain false because lane1 used `while` syntax unsupported by the frozen evaluator. A separately versioned offline evaluator audit is being applied equally; it must not overwrite these original failures.

Real agentic tuning003 scored10/12 at both C1 and C2, failing `general_field_projection` and `general_time_order`. Width15 scored10/12 C1 and9/12 C2; its extra `reasoning_assignment` result exhausted the8,192-token output cap without a final answer. That result is capped/inconclusive, not a proven incorrect completed answer. No overall suite ranking or width15 C2 reasoning-category speed claim is justified.

Before any003 inference requests, an incorrect expanded Git SHA was supplied to the first input freeze. That manifest and TAR remain preserved. The authoritative manifest is **`inputs-manifest.git-correction001.json`**, pointing to verified commit`5571225e866bd124202012bfd325a29087d5fa69`; all156 deployed file hashes are identical between the two snapshots. `inputs-provenance-correction.json` records the correction. Every003 matrix, replay and real-agentic controller explicitly binds the corrected manifest. No model, engine, command or environment changed during the correction. The exact missing README supplement is retained separately as for001/002.

The complete576-file archive was verified locally against transport SHA256`34f87478cd3b65498876940c034aa1f4b4ce6c9b12d16544b79e3f78a9ba8c51` and every member hash/size. The actual API credential was absent from every file. Results reside in `../results/pod-b-fp8-width7-repeat-003/`; the earlier partial and final002 archives remain unchanged.
