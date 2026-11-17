# Correcting permitted while-loop evaluation

The frozen coding prompt permits loops and prohibits imports, attribute access, decorators and module-level executable code. It never prohibits `while`. The original worker accepts `for`, `break` and `continue`, but omits `ast.While`. Pod B width15's coding C2 lane1 therefore encountered an **evaluator coverage gap**, not a demonstrated incorrect answer.

This package preserves every original result and supplies a separately identified correction. `tool_worker.py` differs from the included frozen original by exactly one AST allowlist entry: `ast.While`. Actual CPython implements while/else, break and continue. The safe builtins, source-size/function-count limits, AST restrictions, isolated interpreter, Linux CPU/address-space/file limits and parent timeout remain unchanged. No model-generated code is executed inside the analysis process.

Worker SHA256: `fba76a2b81dd420d5317861be69c8d966f787f5891520e3b46213a4b894cf22c`; original: `926c0005ddb10a973a47c73623e9eb67b925aaa1d107dfc35322d18918012959`.

## Equal offline revalidation

`revalidation-002/revalidation.json` covers all 60 final-code artifacts available across the three local results roots at inventory time, deduplicating identical archive mirrors. Every item was executed under **both** evaluator versions in an isolated child process with the same archived tests. Changed/conflicting inputs fail closed. The archived 80-case speed specs must match all four distinct functions in the pinned expanded fixtures; the agentic files each use their corresponding 20 cases.

| Archived final-code items | Original worker | While-capable worker |
|---|---:|---:|
| 12 speed modules, 80 tests each | 11 pass | 12 pass |
| 48 agentic final files, 20 tests each | 44 pass | 44 pass |

Exactly one semantic result changes: `pod-b-fp8-width15-candidate-002/matrix003-coding-short-c2/.../request_1/generated_module.py` passes all 80 tests. Eleven other speed modules remain passing. Four files from the memory-aborted vLLM003 run remain incomplete/unsuccessful as captured; these are not classified as completed wrong model answers. Agentic final-code replay is not a replay of the tool trajectory and cannot repair a missing final answer, missing tool step, truncation or other task failure.

`revalidation-001` retains the initial identical numerical result and its exact reader. Revision002 additionally pins the fixture file and requires all four distinct speed functions. The new width7 repeat003 was still running at this inventory and is not silently included; it must receive the same evaluator after archival.

## Separate B002 coding C2 qualification

`B002-CODING-C2-VNEXT-002.json` independently rechecks raw SSE accounting, final usage, actual prepared payloads, natural finish/context bounds, archived response-to-code identity, every test-spec hash, whole-device telemetry, zero observed preemptions, raw cache reset/counters/process continuity and C2 overlap. The unchanged reviewed stream analyzer supplies the output rates. Both lanes pass the versioned semantic check.

| Metric | Evaluator-vNext supplemental result |
|---|---:|
| Lane0 / lane1 natural completion tokens | 5,589 / 5,009 |
| Primary whole-output generation TPS | 130.386 / 127.670 |
| C2 active-interval aggregate output TPS | 247.218 |
| Secondary reasoning-interior TPS | 124.189 / 120.788 |
| Both output spans / active union | 39.156 / 42.788 seconds |
| Sampled stage NVML total-free peak | 67,760,488,448 bytes |

The original quality, strict and cache-controller gates remain false in the original archive. The cache controller's recorded returncode1 came from the failed semantic stage; the supplemental reader permits this specific recorded exit only after all independent raw cache checks pass and a saved semantic failure explains it. Counter loss, changed code/payloads, malformed usage, missing memory evidence and failed new semantics still prevent qualification. Zero prefix-cache hit delta was observed, with complete counter coverage. The full B002 server's final guard peak is separately 68,357,521,408 bytes; the table above is the stage sample peak.

No matched coding speedup is claimed here: the same-machine width7 repeat must be revalidated and compared with identical controls. Whole-request speculative counts remain whole-request only (lanes: 4,565/15,345 accepted/proposed over 1,023 rounds; 4,073/14,025 over 935 rounds). They are not reasoning-specific acceptance or physical batched target-forward counts.

## Versioned final-run integration

`../../bench-v3-r3-while` is a separate copy of `bench-v3-r2`. Only the worker execution capability changes. `ripple_bench.py` additionally changes its manifest version string to `3-r3-while`; transport, prompts, sampling, tool routing and metrics code are unchanged. `origin-manifest.json` records old/new hashes and the unchanged files; `.gitattributes` preserves byte identity. The full source closure is in this package's `source-manifest.json`. The original directories remain intact.

The worker path is resolved from the versioned `ripple_bench.py.__file__`, and an actual isolated subprocess routing test proves old v3r2 rejects the finite while submission while v3r3 accepts it. The manifest automatically hashes all local Python files, origin metadata, task file and local tokenizer files. The root input collector must explicitly add `bench-v3-r3-while` before freezing the final server inputs. Do not replace the old worker in a deployed frozen directory. This integration affects actual agentic tool tests and final external checks; speed-bench remains frozen and uses the separate offline correction above.

Existing CLI example for the primary GPU owner, with a **fresh** output directory and already frozen final run inputs:

The authoritative task choice and full C1/C2 binding/reset procedure are now in [FINAL-HELDOUT-RUN-V001.md](../FINAL-HELDOUT-RUN-V001.md). Use the previously planned matrix003 headroom fixture (deployed SHA256 `c3c3dcb2a8d266a63af2a97c2deb4242844fc5aff1f1b9073905d7b27d0769c6`). The earlier example used `bench-expanded/tasks.json`, whose heldout IDs/prompts/oracles match but whose general/reasoning caps are lower; that example is retained in Git history and is superseded here.

```bash
"$PYTHON" /workspace/ripple-opt/bench-v3-r3-while/ripple_bench.py bench \
  --base-url http://127.0.0.1:8000 --engine vllm --model ripple \
  --api-key-env VLLM_API_KEY \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --tasks-file /workspace/ripple-opt/matrix-plan-003/agentic-tasks-headroom.json \
  --split heldout --concurrency 2 --repeats 1 --temperature 0 \
  --max-tokens 8192 --max-turns 8 --timeout 600 \
  --memory-limit-bytes 70000000000 \
  --label final-heldout-while-v001 \
  --output "$RUN_DIR/final-heldout-agentic-c2-while-v001"
```

`--max-tokens` controls coding turns only; text tasks keep their frozen per-task caps. A reasoning task hitting its cap remains inconclusive. This example does not authorize inference from this analysis agent; the primary owns execution, cache control, final source closure and server manifests. C1 can use the same inputs with concurrency1 and a distinct output folder. The final heldout suite has not been run here.

## CPU verification and reproduction

16 package tests pass on Windows: actual finite loops; while/else, break and continue; parent termination of infinite while/for; rejection of mutation and forbidden syntax; genuine versioned worker routing; archived-data regressions for failed semantics, changed code/payload, cache loss, usage mismatch and missing NVML evidence. The 46 inherited harness tests pass as well. The inherited old origin pin initially failed as expected after the worker change; that log is retained, and the new origin records the intentional delta. Windows tests demonstrate the isolated parent timeout; Linux RLIMIT enforcement is retained from source and was not freshly executed on this Windows host. No GPU/network calls were used.

From the analysis checkout:

```powershell
& .venv/Scripts/python.exe -B -m unittest discover -s ripple-inference/research/evaluator-while-v001 -p test_*.py -v
& .venv/Scripts/python.exe -B -m unittest discover -s ripple-inference/bench-v3-r3-while -p test_*.py -v
& .venv/Scripts/python.exe -B ripple-inference/research/evaluator-while-v001/revalidate.py --archive-root ripple-inference/results --archive-root ../pod-a-prefill/ripple-inference/results --archive-root ../pod-b-speculation/ripple-inference/results --fixtures ripple-inference/bench-expanded/tasks.json --output FRESH_REVALIDATION_DIR
& .venv/Scripts/python.exe -B ripple-inference/research/evaluator-while-v001/qualify_coding.py --stage ../pod-b-speculation/ripple-inference/results/pod-b-fp8-width15-candidate-002/matrix003-coding-short-c2 --revalidation FRESH_REVALIDATION_DIR/revalidation.json --cache-helper ../../benchmark/cache-control-v002/run_cold_stage.py --output FRESH_QUALIFICATION.json
```

Tests needing the B002 archive skip explicitly if that archive/original helper is absent. Comparison and qualification artifacts report their exact source/input hashes; no old metric or benchmark artifact is rewritten.
