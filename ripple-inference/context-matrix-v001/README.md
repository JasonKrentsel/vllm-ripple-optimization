# Meaningful general and coding context sweep v001

This is a tuning dataset, separate from every unconsumed heldout fixture. It has 16 groups and 24 requests per configuration: general/coding × actual input targets 4,096/32,768/65,536/114,688 tokens × C1/C2. Every request reserves 4,096 output tokens, uses temperature 0, and ends naturally. No minimum generation length, forced continuation or padding-output request is used.

General tasks reconcile 16 requested accounts from a distributed export. Each has three out-of-order revisions; the answer must select the latest complete record and sum selected quotas. Required records span the entire document. Other records are valid accounts in the same export, not unrelated text. The semantic JSON oracle rejects missing/extra/wrong records, wrong sums and duplicate keys.

Coding tasks implement an invoice function from a repository export: 12 SKU prices/weights, three regional shipping rules and a membership policy are distributed across the document. Other catalog files represent the wider repository; only the named 12 SKUs are in the API contract. The submitted function runs against 96 deterministic independent cases, including every SKU/region/member combination, duplicates, zero/empty inputs and mixed baskets. The external checker uses the separately pinned v3-r3-while worker in an isolated child with the existing limits. No model-generated code executes in the controller process.

This workload measures retrieval plus arithmetic/code synthesis with controlled relevant facts. It is not a claim that every token must be attended equally, a realistic full repository distribution, or a comprehensive reasoning benchmark. Capped/incorrect outputs remain unqualified. Outputs too short for the frozen 512-token window remain visible without a qualified sustained-speed score.

The transport/measurement runner is copied from frozen speed-bench. Its only changes permit the new context labels, require prepared natural-output inputs, point the default external oracle here, and describe the actual context targets. Client transport and phase measurement remain unchanged. The new external oracle is used for both categories. v3-r3 worker execution is explicit; the older worker imported by the frozen transport is not used for these external checks.

## CPU preparation

Use the already installed tokenizer; no weights or network download is needed. Prepare once and reuse the exact files across configurations. C1 lane 0 and C2 lane 0 are identical for a given task/context; C2 lane 1 has a distinct deterministic seed and independent document. Reset before each group so cross-group reuse is not mistaken for a cold result.

```bash
PY=/workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python
ROOT=/workspace/ripple-opt
PACKAGE_ROOT="$ROOT/context-sweep-v001"
PKG="$PACKAGE_ROOT/context-matrix-v001"
# LOCK_SHA is the published SHA256 of source-lock.json, supplied explicitly.
"$PY" -B "$PKG/verify.py" --root "$PACKAGE_ROOT" --expected-lock-sha256 "$LOCK_SHA"
PREP="$ROOT/prepared/context-matrix-v001"
"$PY" -B "$PKG/prepare.py" --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 --output "$PREP"
```

Preparation checks actual chat-template counts, the 131,072 window and a 128-token target tolerance. `prepared-audit.json` binds each prepared file, generator/oracle sources and tokenizer/template hashes. There is no claim of actual-tokenizer preparation until the GPU owner runs this CPU step. The package's CPU tests use a toy tokenizer solely to validate fitting/integrity logic.

## One owned stage at a time

The owner must include this package, `source-lock.json`, v3-r3 worker closure and prepared files in a supplemental input snapshot. Preserve the original server manifest. The benchmark binds the original authoritative server manifest with `--server-manifest`; it separately hashes the supplemental package lock via `--reasoning-tasks`/`--code-tasks`, all package Python files, external oracle and exact prepared file. Save the supplemental archive hash alongside the original server binding. Check installed sources against the source lock before any request.

```bash
RUN_ID=REPLACE_WITH_OWNED_RUN
RUN_DIR="$ROOT/runs/$RUN_ID"
SERVER_INPUTS=REPLACE_WITH_EXPLICIT_AUTHORITATIVE_SERVER_MANIFEST
GROUP=meaningful-general-4k-c1
# Select a group filename from PREP; concurrency and context are filtered below.
"$PY" "$ROOT/run_authenticated.py" "$PY" "$ROOT/reset_owned_prefix.py" "$RUN_ID" --label "$GROUP"
"$PY" "$ROOT/run_authenticated.py" "$PY" -B "$PKG/run_speed.py" \
  --engine vllm --model ripple --base-url http://127.0.0.1:8000 --api-key-env VLLM_API_KEY \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --prepared "$PREP/$GROUP.json" --categories general,coding --contexts 4k,32k,64k,114k --concurrencies 1,2 \
  --reasoning-oracle "$PKG/oracle.py" --reasoning-tasks "$PKG/source-lock.json" --code-tasks "$PKG/source-lock.json" \
  --server-manifest "$SERVER_INPUTS" --cache-label context-v001-reset-before-group \
  --max-cases 1 --timeout 600 --memory-limit-bytes 70000000000 --output "$RUN_DIR/context-v001-$GROUP"
"$PY" "$ROOT/snapshot_evidence.py" "$RUN_ID" --label "after-$GROUP"
"$PY" "$ROOT/cache-control-v002/validate_matrix_streams.py" \
  --stage-dir "$RUN_DIR/context-v001-$GROUP" --strict-dir "$ROOT/bench-v3-r2" \
  --output "$RUN_DIR/strict-context-v001-$GROUP.json"
```

Review the reset result before inference. Always capture post-stage evidence even when inference exits nonzero; keep raw responses and checker failures. The old matrix cache wrapper's fixed stage allowlist does not cover these groups; use the already owned reset/snapshot scripts and preserve their raw counter/process evidence. No server changes occur in this package.

Run the full matched 16-group matrix on each configuration. Suggested order for early visibility: 4K C1/C2 for both categories, then 32K/64K/114K C2, then the remaining C1 groups. This order does not authorize selective omission or promotion. Runtime is unmeasured; natural reasoning and prefill duration can vary. Keep every omitted, capped or incorrect case explicit. Compare only identical prepared groups. Whole-request speculative counters must not be labeled reasoning-phase acceptance.

CPU tests: `python -B -m unittest discover -s context-matrix-v001 -p test_context.py -v`. They check all size targets, record distribution/integrity, independent arithmetic edges, correct and deliberately wrong generated modules, and syntax restrictions through the actual isolated worker.


The release archive installs into an isolated sibling dependency tree under `context-sweep-v001`; it must not overwrite the existing shared benchmark paths. The source lock pins every included source/dependency file, including the full v3-r3 evaluator closure. Original owned reset/snapshot scripts and their server-manifest bindings remain authoritative for lifecycle and cache evidence.
