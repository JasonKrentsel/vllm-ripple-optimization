# Matrix003: general headroom and a scheduling control

This is a new immutable plan; all matrix002 artifacts remain unchanged. Its first general c1 trial exhausted the 4,096-token cap entirely in reasoning, so that trial stays capped and unqualified. The primary agent reported 4,093 reasoning tokens, no final content and no repeated nonempty lines. **8,192 is the next bounded general cap, not a completion guarantee.** Both comparison configurations must use it; do not compare a capped4K baseline against an8K candidate as a matched success.

| Stage | Concurrency | Requests | Output cap each | Timeout |
|---|---:|---:|---:|---:|
| general-short-c1 | 1 | 1 | 8,192 | 600 s |
| coding-short-c1 | 1 | 1 | 8,192 | 420 s |
| general-short-c2 | 2 | 2 | 8,192 | 900 s |
| coding-short-c2 | 2 | 2 | 8,192 | 600 s |
| reasoning-short-c1 | 1 | 1 | 16,384 | 420 s |
| reasoning-short-c2 | 2 | 2 | 16,384 | 600 s |
| reasoning-32k-c2 | 2 | 2 | 16,384 | 900 s |
| reasoning-128k-c2 | 2 | 2 | 16,384 | 1,200 s |

Totals: **8 groups / 13 requests per configuration**, at most163,840 generated tokens. Natural EOS, temperature0, fixed workloads and existing quality checks remain unchanged. Only general requests gain headroom; coding stays8,192 and scheduling16,384. The new scheduling c1 group uses the same successful scheduling task; assignment remains prospectively excluded, with its historical failures preserved. The128K bucket remains a131,072-token total window with a114,560-token prompt target and16,384-token reserve plus128-token margin.

Copy this folder to `/workspace/ripple-opt/matrix-plan-003`, then prepare with the existing local tokenizer:

```bash
bash -n /workspace/ripple-opt/matrix-plan-003/commands.sh
bash /workspace/ripple-opt/matrix-plan-003/commands.sh prepare
```

This makes **four** prepared files under `/workspace/ripple-opt/prepared/matrix-plan-003/`: `general`, `coding`, `reasoning-short`, `reasoning-long`. General preparation alone uses `--max-output-tokens8192` (spelled as separate CLI option/value in the script). No global override changes coding or reasoning. The frozen built-in general task definition retains its original default metadata; the actual prepared request cap is explicitly8,192 and is rechecked by the CPU audit and saved request payload. The audit expects exactly eight groups, verifies token counts/reserves, hashes all requests and records c2 prefix overlap. No real-tokenizer preparation or GPU execution was performed locally for this version.

Use the separate `cache-control-v002` wrapper for timed stages. Example after the primary agent starts an appropriate private-loopback server:

```bash
python /workspace/ripple-opt/cache-control-v002/run_cold_stage.py \
  --engine vllm --stage general-short-c1 \
  --run-dir /workspace/ripple-opt/runs/ACTUAL_RUN_ID \
  --server-manifest /workspace/ripple-opt/runs/ACTUAL_RUN_ID/inputs-manifest.json
```

Run one named stage at a time. The new wrapper points to plan003/prepared003, verifies all four prepared-file roles and the new auditor hash, and writes `matrix003-STAGE` and `cache-control-matrix003-STAGE` directories. It keeps the **existing cache-policy label** `matrix002-local-cache-reset-per-group`: that label identifies unchanged reset semantics, not the fixture version. This lets unchanged coding/scheduling payloads remain comparable across plan versions when all content/hash, strict, quality, memory and cache gates pass.

The new short c1 scheduling group can serve as a repeated control without regenerating its prompt. For an additional repeat, give the wrapper a fresh child output root such as `RUN/repeat-002` while keeping `--server-manifest RUN/inputs-manifest.json` pointed at the actual server. It reuses the exact prepared input and resets local cache again. Preserve each repeat separately; do not overwrite the first result or manufacture repeat-index changes in the fixture.

Plan002 coding and scheduling requests are unchanged in plan003. Source metadata/path differences alone do not establish a workload difference, but the final comparator must confirm exact prepared task/messages and actual payloads. General has a changed cap and is a different comparison version. C1 still equals c2 lane0 because the frozen seed excludes concurrency; every timed group therefore needs the same explicit cache-reset procedure. The primary agent owns exclusive traffic, feature/capacity validation and the70,000,000,000-byte NVML ceiling.

Actual agentic tuning/held-out commands and `agentic-tasks-headroom.json` are carried forward unchanged in behavior. They remain optional, additional tasks, not part of the8/13 matrix count. See plan002 for their cap semantics and small-turn speed coverage limitations. This plan does not change the frozen harness, source or historical grading. `source-manifest.json` records the parent plan hash, unchanged deployed source hashes and all new package hashes.
