# Separate matched headroom comparison

This offline reader treats the 16,384-token output budget as a separate condition. It never replaces the original 4,096-cap matrix or its flags. No completed paired headroom result is asserted here.

The nine-group selection is pinned to `c977f97ac79c3dab79ce7570be274dce1c3f46d94f9fca0675644c01e946e988`; its prepared audit is `d827943b98ad5a8eb72f3ec9a2fde950f57ddd133e1feff6341855aa064db15f`. The subset was frozen from the union of original A026/B005 cap-containing groups before these diagnostic runs. It has 13 requests. The same selected groups and exact prepared bytes must be used on both configurations, including selected groups that originally passed on one side. Original functional failures are not excused by this condition.

The reader first calls the independently reviewed original reader's `bind_run` at exact SHA256 `8d17b294cd3f5292e4deea454e8d5f26b50a1e6155c5aa008bbc83cbcccba624`. It then verifies the separate headroom controller, source supplement, selected-input audit and every prepared file. Reversing only outer `requests[*].max_tokens` from 16,384 to 4,096 must reproduce each complete original prepared object exactly. Messages, task metadata, seeds, tokenizer identity and local counts therefore remain unchanged. Nested task metadata retains its historical 4,096 cap; the external oracle does not use that field to truncate output. Actual HTTP requests must use 16,384 and fit 131,072 with their prompt counts.

Controller pins are A `7aa4a2c3...` and B `a199bdea...`. Headroom reset/snapshot/strict paths are explicitly distinct: `prefix-reset-headroom-GROUP`, `evidence-after-headroom-GROUP`, `strict-context-headroom-GROUP.json`, and stage `context-headroom-GROUP`. The original reader and original folders remain unchanged. All timing, cumulative-token accounting, overlap and telemetry calculations still call the existing frozen readers; this version adapts provenance and condition checks only.

```powershell
.venv/Scripts/python.exe -B ripple-inference/research/context-headroom-comparison-v001/compare_headroom.py `
  --pair a026-a027 --a COMPLETE_A026_ARCHIVE --b COMPLETE_A027_ARCHIVE `
  --original-prepared-a EXACT_ORIGINAL_PREPARED_A --original-prepared-b EXACT_ORIGINAL_PREPARED_B `
  --prepared-a EXACT_HEADROOM_PREPARED_A --prepared-b EXACT_HEADROOM_PREPARED_B `
  --source-lock ripple-inference/context-matrix-v001/source-lock.json `
  --cache-helper ORIGINAL_DAE4399_CACHE_HELPER --model-manifest EXACT_COMMON_MODELS_LOCK `
  --output FRESH_HEADROOM_ANALYSIS_DIRECTORY
```

For B select `b005-b006` with its own same-pod archives. The report retains per-lane all-output and secondary reasoning rates, first512 coverage, natural completion lengths, exact request/output hashes, aggregate union rates, common overlap, request-wide speculative statistics, cache evidence, memory and failures. No ratio qualifies until source/model/input, quality, accounting, overlap, cold-reset, process and memory gates pass. Missing or capped stages remain visible. Cross-pod comparisons are refused.

Eleven CPU tests pass, including altered messages/seed/task rejection, wrong-cap/window refusal and the inherited archived-stream/control tests. The exact released prepared archive was also independently decoded: all nine groups/13 requests differ only at outer caps; maximum prompt plus cap is 131,071. This is CPU preparation evidence, not a runtime or throughput result. See `prepared-check.json`.

Independent review cleared exact reader SHA256 `3443df94acd82038dab7c907974b33fb21843846d39582c0663f51cfd73e4b03`. The reviewer reproduced all 11 tests, verified the frozen release transformation and controller pins, and confirmed that control/stage function ASTs match original reader8d17 after only the documented path/cap substitutions. No completed paired runtime result is implied by this clearance.
