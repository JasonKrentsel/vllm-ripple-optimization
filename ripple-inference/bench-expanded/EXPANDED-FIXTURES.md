# Expanded deterministic inference fixtures

Prepared November 16, 2026. This is a supplemental workload pack, not a runtime benchmark result. The deployment harness in `work/bench/` was left unchanged.

## Files and validation

`work/bench-expanded/tasks.json` contains 24 tasks: 12 tuning and 12 held-out, with four general, four reasoning, and four coding tasks in each split. It works with the existing `ripple_bench.py bench --tasks-file` interface. `build_fixtures.py` regenerates the pack with seed 20261116 and writes SHA256 hashes in `fixture-validation.json`.

Eight coding reference implementations passed all **194 deterministic cases**, including input-mutation checks; every deliberately defective starting implementation failed at least one case. Five local CPU-only tests passed, including all eight full read/write/run-tests/final-answer loops with scripted model responses and real Python test subprocesses. No endpoint or GPU was contacted. This establishes harness behavior, not model quality or serving compatibility.

`reference-solutions.json` and `reasoning-oracles.json` are evaluator-side evidence. Do not insert them into model prompts or retrieval context. The model can see coding tests through the normal `run_tests` feedback, as in an ordinary small repair task. Held-out means the task family is withheld from configuration selection; it does not mean its tests are concealed during its eventual agent loop.

## Coverage

| Category | Tuning tasks | Held-out tasks | Correctness check |
|---|---|---|---|
| General | Latest status, field projection, UTC ordering, instruction/data boundary | Latest owner, table filter, numeric version sort, data boundary | Exact final answer |
| Reasoning | Minimum assignment, blocked-grid paths, weighted interval selection, exact subset sum | Topological order count, constrained move sequences, minimum tour, modular constraints | Final integer, independently enumerated oracle |
| Coding | Window sums, ledger aggregation, LRU misses, timestamp/tombstone reconciliation | Run-length encoding, exact ties-to-even rounding, deterministic topological sort, wildcard matching | Actual file edits and tests; all cases must pass; no input mutation |

The coding worker is the existing constrained Python runner: no imports, attributes, arbitrary shell, network, or filesystem calls inside generated code. Tools perform the actual scoped file operations and tests. This restricts the programming surface and should be reported with results. These are small synthetic utility exercises, not SWE-bench, Terminal-Bench, broad agent benchmarks, or a representative estimate of all coding work.

General tasks deliberately have short exact answers and are useful for latency/correctness, not sustained decode throughput. Reasoning tasks allow 4096 output tokens and grade the final answer; a correct integer does not certify every reasoning step. Coding generation uses the CLI `--max-tokens` per turn and the existing eight-turn cap. Do not combine reasoning and final text token counts inferred by separate re-encoding and present that sum as server usage.

## Suggested bounded sequence

1. Run the existing functional `smoke` for the exact candidate, including schema and tools, before these tasks.
2. Run the tuning split once at concurrency 1 to identify errors. Use identical inputs, target/draft revisions, tokenizer, template, sampling, output caps, and tools for speculation-on/off.
3. For viable configurations, repeat the tuning split at concurrency 1 and 2. Measure each category separately for latency/decode comparisons; additionally run the mixed suite at concurrency 2 for aggregate task throughput. Mixed-category queueing affects individual latencies.
4. Compare successful task latency alongside success rate and every failure. Do not select a faster candidate merely because its slowest tasks failed. Report paired latency only for tasks both candidates completed, and disclose that selection.
5. Select finalists before using the held-out split. Then run held-out checks with the same limits. If held-out results guide another optimization, mark that set as consumed and preserve a fresh evaluation set for later claims.

Example on the pod, after the primary uploads both directories alongside each other:

```bash
python work/bench/ripple_bench.py bench \
  --base-url http://127.0.0.1:8001 --model ripple \
  --tokenizer /path/to/already-downloaded/tokenizer \
  --tasks-file work/bench-expanded/tasks.json --split tuning \
  --repeats 1 --concurrency 1 --max-tokens 4096 --max-turns 8 \
  --memory-limit-bytes 70000000000 \
  --label candidate-spec-on --output /path/to/new-run-directory
```

The tokenizer path and served model name are placeholders: use inventory evidence. This command does not start or change a server. Only the primary schedules GPU runs, and its existing memory watchdog must cover them.

## Evidence to retain

Keep the exact fixture bytes/hash, complete harness-directory hashes, server launch/configuration/environment manifest, tokenizer and template hashes/revisions, and raw request/SSE/response/tool/test artifacts. The frozen harness currently hashes its main file in its own manifest; preserve the other hashes externally. Raw server usage is authoritative for output token counts. Missing draft counters remain unavailable, not zero. Preserve proposed, verified, accepted, and speculative-step counts separately; do not apply a third-party denominator convention to a server with different documented semantics.

Long-context capacity and quality remain separate gates. Passing this suite does not establish two concurrent 131072-token windows or the whole-device 70,000,000,000-byte ceiling.
