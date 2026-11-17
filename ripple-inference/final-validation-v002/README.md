# Final heldout agentic controller v002

This separate version selects the reviewed isinstance-capable worker before the first heldout use. The original v001 controller, all timed matrix sources and all old results remain unchanged. Controller behavior, task bytes, caps and ownership/memory/runtime rules are identical.

This controller runs one heldout suite on an already owned, ready vLLM server. It does not start, stop or reconfigure the server. C2 is the first heldout use; C1 is a separately invoked repeat after the owner reviews C2. Development and CPU tests consumed no heldout inference requests.

The exact task file remains `matrix-plan-003/agentic-tasks-headroom.json`, SHA256 `c3c3dcb2a8d266a63af2a97c2deb4242844fc5aff1f1b9073905d7b27d0769c6`. It is the deployed CRLF byte version. Do not substitute the byte-different normalized Git copy. The selected worker is `bench-v3-r4-isinstance/tool_worker.py`, SHA256 `7b45e098ddadcf0b71ad50794331aca42be9939d70dfa4efe67b8673f5d4e011`. All 19 harness files are pinned by `source-lock.json`, along with the existing owned reset, authentication and snapshot helpers and the exact reviewed cache helper.

Before execution, the owner collects a fresh authoritative server-input manifest containing the live config, guard, every source-lock entry, this controller and its source lock. The CLI requires that exact manifest path and SHA256 plus the assigned GPU UUID. Existing immutable server manifests remain preserved; a fully populated final supplemental manifest may be selected explicitly. The controller verifies current bytes against both the lock and supplied manifest, recorded/live config equality, ready guard state, strict whole-GPU peak below 70,000,000,000 bytes, and the existing `/proc` ownership validator before resetting. Existing reset logic checks idle counters and performs only a nonforcing prefix reset.

General requests use the task file's 4,096-token cap; reasoning uses 8,192; coding uses `--max-tokens 8192` per assistant turn, at most eight turns. Both concurrency modes use temperature zero, one repetition and exactly the same task/worker bytes. No cap retry or forced continuation is automatic.

```bash
ROOT=/workspace/ripple-opt
PY=REPLACE_WITH_SELECTED_VENV_PYTHON
RUN_ID=REPLACE_WITH_FROZEN_FINAL_RUN
SERVER_INPUTS=REPLACE_WITH_EXPLICIT_COMPLETE_FINAL_INPUT_MANIFEST
SERVER_SHA=REPLACE_WITH_VERIFIED_MANIFEST_SHA256
GPU_UUID=REPLACE_WITH_ASSIGNED_GPU_UUID
# Explicit operator bound chosen for this invocation; this example is 30 minutes.
"$PY" -B "$ROOT/final-validation-v002/run_agentic.py" "$RUN_ID" \
  --server-manifest "$SERVER_INPUTS" --server-manifest-sha256 "$SERVER_SHA" \
  --expected-gpu-uuid "$GPU_UUID" --python "$PY" --concurrency 2 \
  --max-runtime-seconds 1800

# Only after C2 evidence has been reviewed; this is a repeat, not fresh heldout use.
"$PY" -B "$ROOT/final-validation-v002/run_agentic.py" "$RUN_ID" \
  --server-manifest "$SERVER_INPUTS" --server-manifest-sha256 "$SERVER_SHA" \
  --expected-gpu-uuid "$GPU_UUID" --python "$PY" --concurrency 1 \
  --max-runtime-seconds 1800 \
  --prior-c2-controller "$ROOT/runs/$RUN_ID/final-agentic-controller-c2-001/summary.json"
```

The interpreter entry path is preserved without resolving a virtual-environment symlink. Runtime is explicitly selected by the operator and recorded; the historical goal deadline remains metadata because the user relaxed the original schedule. A timed-out benchmark terminates only its newly created process group. Read-only snapshot cleanup may require another 45 seconds. Existing evidence directories cause refusal rather than overwrites.

After any attempted reset/benchmark, the controller attempts the existing post-suite snapshot even when a suite returns nonzero. It retains return codes, raw summary/hash, command timestamps, reset evidence, snapshots and output hashes. If a snapshot fails, it copies available state/log/telemetry into a fallback evidence directory. `controller_pass` requires all 12 saved tasks passing, successful commands and a passing saved memory flag; it is still an execution/coverage result, not final scientific qualification. Independently review strict cumulative token reconciliation, final quality, process/counter continuity, complete NVML coverage, output-phase overlap and per-category speed. Whole-request speculative statistics cannot be attributed to reasoning alone.

Thirteen CPU tests exercise refusals and failed-suite retention without network or GPU calls. Process-group system calls are mocked on Windows, so this is not fresh Linux execution evidence. The inherited46 harness tests passed again;14 offline evaluator/gate tests cover the builtin change. Three added final-version tests prove the controller byte delta, unchanged harness runtime files and actual sibling-worker selection. An initial harness test exposed missing analyzer-pin metadata in the new origin manifest; that metadata was restored before release. The earlier WIP controller and pause note remain in Git history; they were never executed on a GPU.
