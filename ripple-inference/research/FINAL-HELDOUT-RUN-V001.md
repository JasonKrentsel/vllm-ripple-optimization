# Authoritative final heldout execution note

Use **`matrix-plan-003/agentic-tasks-headroom.json` with `bench-v3-r3-while/ripple_bench.py`**. This supersedes the task-file example in the initial while-evaluator README and the older harness path in `FINAL-VALIDATION-PLAN.md`. No heldout request has been executed as part of this reconciliation.

The two task files contain the same heldout IDs, prompts, test cases and oracles, but their text-output caps differ. The original `bench-expanded/tasks.json` allows 1,024 tokens for general tasks and 4,096 for reasoning. The previously planned headroom file allows 4,096 and 8,192 respectively. Coding definitions are identical; the coding-turn cap comes from CLI `--max-tokens 8192`. Choosing the original file would silently reduce the planned heldout output budget.

## Exact chosen bytes and caps

The deployed **CRLF headroom file** is authoritative for this final run:

- Remote path: `/workspace/ripple-opt/matrix-plan-003/agentic-tasks-headroom.json`.
- SHA256: `c3c3dcb2a8d266a63af2a97c2deb4242844fc5aff1f1b9073905d7b27d0769c6`.
- A byte-exact committed copy is [bound-agentic-tasks-headroom.json](pod-b-width15-complete-analysis-v001/bound-agentic-tasks-headroom.json). Its role remains the matrix003 headroom fixture; do not change its prompts, answers, tests or caps.
- The Git LF variant hashes to `6a86b63780553f10ff10fbc33af8e4b821d35ec7a679721f68a1027ad299441f`. It parses identically but does **not** satisfy the chosen byte pin. Preserve whichever existing source is being audited; do not silently normalize it during final staging.
- Canonical parsed heldout-record SHA256: `a1416d977506efa82b0ba373ea1c08501e00244e5a55524540913bffdc489e71`, using sorted JSON keys, compact separators and UTF-8 without ASCII escaping.
- While worker SHA256: `fba76a2b81dd420d5317861be69c8d966f787f5891520e3b46213a4b894cf22c`. The separate harness keeps the original tool isolation and execution bounds.

| Category | Heldout IDs | Output cap |
|---|---|---:|
| General | `general_latest_owner`, `general_table_filter`, `general_version_sort`, `general_data_boundary` | 4,096 per request |
| Reasoning | `reasoning_orders`, `reasoning_step_sequences`, `reasoning_tour`, `reasoning_remainders` | 8,192 per request |
| Coding | `code_runs`, `code_rounding`, `code_topological`, `code_glob` | 8,192 per assistant turn, at most eight turns |

Both concurrency modes use these exact caps, temperature0, one repetition and the same task/harness bytes. The `--max-tokens` CLI option controls coding turns; it does not override the general/reasoning caps in the task file. Natural cap exhaustion remains inconclusive and is retained; no forced continuation or cap increase follows silently.

## Bind the final server before inference

The GPU owner must freeze the final configuration and record its **exact authoritative server-input manifest path and SHA256** before the first request. Use an explicitly named correction/supplement if that is the authoritative file; never automatically substitute an invalid old manifest. The benchmark CLI itself has no `--server-manifest` option.

The outer final-run controller or binding artifact must therefore record and verify:

1. Run ID, config hash, live owned server/supervisor identity and GPU UUID; the server-input manifest's path/hash and model/tokenizer/dependency/source identities.
2. All 19 files under `bench-v3-r3-while`, including the new worker and `origin-manifest.json`, plus the selected CRLF headroom file. Include this directory explicitly in the input collector before freezing; the prior collector enumerates directories.
3. The exact command argv, requested concurrency, fixed caps and source hashes; timestamps bracketing execution; completion/exit status; benchmark manifest/summary hashes. The benchmark manifest independently hashes its local Python files, origin metadata, task file and tokenizer files.
4. The complete idle-reset evidence and post-suite snapshot paths/hashes. Verify live config equality, process continuity, zero active requests before reset, successful nonforcing reset, stable counter coverage, and post-suite counters. Preserve nonzero command exits rather than treating controller completion as quality success.

The harness source closure is recorded in [the evaluator package manifest](evaluator-while-v001/source-manifest.json). It identifies the unchanged files and intentional worker/version/documentation deltas. Runtime tests passed: 16 evaluator tests and 46 inherited harness tests, including actual subprocess routing to the new worker. This note changes no runtime code or fixtures.

## C2 first, then an explicitly labeled C1 repeat

The first heldout use is C2, matching the prior final plan and the concurrent-serving objective. C1 reuses the same already consumed heldout inputs and is a **repeat**, not a second unseen heldout trial. Use separate output directories and a fresh reset before each entire suite. Do not reset between tool turns; natural tool-history prefix reuse is part of the workload. These commands are for the primary GPU owner only and have not been executed here.

```bash
ROOT=/workspace/ripple-opt
RUN_ID=REPLACE_WITH_FROZEN_FINAL_RUN
RUN_DIR="$ROOT/runs/$RUN_ID"
PY=REPLACE_WITH_SELECTED_VENV_PYTHON
TOKENIZER=/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4
TASKS="$ROOT/matrix-plan-003/agentic-tasks-headroom.json"
SERVER_INPUTS=REPLACE_WITH_EXPLICIT_AUTHORITATIVE_MANIFEST_PATH
# The owner verifies TASKS equals c3c3... and binds SERVER_INPUTS as described above.

"$PY" "$ROOT/run_authenticated.py" "$PY" "$ROOT/reset_owned_prefix.py" \
  "$RUN_ID" --label final-heldout-agentic-c2-first
"$PY" "$ROOT/run_authenticated.py" "$PY" -B "$ROOT/bench-v3-r3-while/ripple_bench.py" bench \
  --engine vllm --base-url http://127.0.0.1:8000 --model ripple \
  --api-key-env VLLM_API_KEY --tokenizer "$TOKENIZER" \
  --tasks-file "$TASKS" --split heldout --concurrency 2 --repeats 1 \
  --max-turns 8 --max-tokens 8192 --temperature 0 --timeout 600 \
  --memory-limit-bytes 70000000000 \
  --label final-heldout-agentic-c2-first-reset-before-suite \
  --output "$RUN_DIR/final-heldout-agentic-c2-while-001"
"$PY" "$ROOT/snapshot_evidence.py" "$RUN_ID" --label after-final-heldout-agentic-c2-first

# Review and preserve C2 results before this separate repeat.
"$PY" "$ROOT/run_authenticated.py" "$PY" "$ROOT/reset_owned_prefix.py" \
  "$RUN_ID" --label final-heldout-agentic-c1-repeat
"$PY" "$ROOT/run_authenticated.py" "$PY" -B "$ROOT/bench-v3-r3-while/ripple_bench.py" bench \
  --engine vllm --base-url http://127.0.0.1:8000 --model ripple \
  --api-key-env VLLM_API_KEY --tokenizer "$TOKENIZER" \
  --tasks-file "$TASKS" --split heldout --concurrency 1 --repeats 1 \
  --max-turns 8 --max-tokens 8192 --temperature 0 --timeout 600 \
  --memory-limit-bytes 70000000000 \
  --label final-heldout-agentic-c1-repeat-reset-before-suite \
  --output "$RUN_DIR/final-heldout-agentic-c1-while-001"
"$PY" "$ROOT/snapshot_evidence.py" "$RUN_ID" --label after-final-heldout-agentic-c1-repeat
```

Inspect each command result. On benchmark failure, capture the post-suite snapshot and retain partial/raw evidence, but do not qualify the suite. A reset failure blocks that suite's launch. `SERVER_INPUTS` is for the outer binding/controller; it is intentionally not passed as an unsupported benchmark argument. The loopback administrative reset route does not gain API-key authentication merely because it runs through the authenticated wrapper.

After each suite, independently check raw cumulative usage, final reconciliation, natural finish, correctness, category coverage, C2 output overlap and complete under-limit NVML samples. A mixed C2 suite may lack same-category overlap even when requests of different categories overlap; do not promote that category into a C2 speed claim. Preserve whole-request speculative counters without assigning them to reasoning phases.

The separate fresh distributed-record long-context heldout pair remains governed by the existing final plan and its frozen prepared files. This task reconciles only the agentic heldout CLI and source binding; neither heldout workload has been consumed by this analysis.
