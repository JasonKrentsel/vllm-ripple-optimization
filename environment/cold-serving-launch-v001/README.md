# Cold baseline 014 launch package

Source baseline: `configs/baseline-vllm-dflash-fp8kv-005.json`. Run ID: `cold-vllm-baseline-014`. New venv: `/workspace/ripple-opt/venvs/vllm-offline-check-001`. Fresh cache root: `/workspace/ripple-opt/cold-serving-check-001`.

`cold-vllm-baseline-014.json` preserves every baseline005 serving argument after executable argv[0], including DFlash 7, BF16 draft KV, FP8 target KV, context 131072, max sequences 2, chunk 1024, fraction .655, captures [1,2,8,16], parsers and per-request statistics. Guard memory/runtime/startup controls are unchanged. Only run metadata, restored executable and the audited cache/offline environment overlay differ. The engine PATH becomes the restored venv bin followed by the original system CUDA/bin paths. No old cache is cleared or copied.

The primary reports the current default FlashInfer cubin directory has zero files. This improves the prospect that an empty explicit cubin directory will work, but is not a cold-start result. `FLASHINFER_NO_DOWNLOAD=1` remains enabled. Any missing dependency should fail visibly.

Copy this entire directory to a new staging path on the pod, preserving bytes. The helper pins the baseline, guard, provenance and candidate config hashes in `pins.json`. It defaults to CPU-only `check`; explicit `--mode launch` is the only mode that starts the existing GPU-owning guard. The helper itself never imports Torch, NVML or FlashInfer or queries the GPU. It runs read-only tool version commands, including nvcc/ptxas/GCC/G++/ninja/uv/ldd, and a standard-library Python identity command.

```bash
NEWPY=/workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python
STAGE=/workspace/ripple-opt/cold-serving-launch-v001
# Substitute the actual archived passing environment report path.
REPORT=/absolute/path/to/offline-environment-check-001.json
"$NEWPY" "$STAGE/cold_launch.py" --mode check \
  --baseline /workspace/ripple-opt/configs/baseline-vllm-dflash-fp8kv-005.json \
  --guard /workspace/ripple-opt/scripts/serve_guarded.py \
  --provenance /workspace/ripple-opt/environment/provenance.json \
  --environment-report "$REPORT"
```

After that succeeds, use the same command with `--mode launch`. The primary owns execution; no command above has been run on the pod by this subagent. Confirm the primary's actual repository paths rather than assuming that config/provenance files are already at the example locations.

Preflight refuses existing runtime/cache roots, symlinks/escaped roots, inherited remote-cache or execution/compiler override variables, changed tool output, the wrong Python build/venv, a nonpassing 199-package report, changed input hashes, or changed serving parameters. A reported environment difference requires investigation; do not silently weaken the checks. Existing harmless inherited cache paths are replaced by the explicit new overlay. Known compiler variables must equal the original recorded environment; the original records only PATH. Binary hashes are newly recorded, while matching historical tool version output does not prove historical binary identity.

Launch repeats root checks, creates the fresh cache root exclusively, copies the unchanged guard and exact config/source inputs into `inputs/`, and starts that copied guard with `start_new_session=True`, no shell and closed stdin. The guard retains its existing API-key handling, GPU-idle check, NVML sampling, ceiling enforcement and owned engine process-group termination. No new endpoint is added. The helper exits after recording the guard PID; this does **not** mean the server is ready. The guard remains detached and owns the engine.

Evidence is under the new cold root: `preflight.json`, `inputs/`, `guard.log`, `launch-receipt.json`. Normal server state/log/telemetry stay under `/workspace/ripple-opt/runs/cold-vllm-baseline-014`. Primary should inspect guard state/readiness, freeze these artifacts into the historical record, then perform required feature/capacity validation. To stop the owned experiment, signal the recorded guard PID so its unchanged cleanup stops the engine group; do not terminate an unrelated process.

This is per-library offline mode, not OS network isolation. The namespace probe was denied. Model snapshots/system CUDA toolchain remain declared local dependencies. Empty caches can trigger long compilation and different autotuning outcomes; startup timeout and memory guard remain the baseline values. Speed ranking requires a separate warmed matched run.

Five focused CPU tests cover root refusal, inherited overrides, serving-argument drift, toolchain mismatch and detached unchanged-guard launch. Tests use a mocked subprocess for launch and never run a GPU server.
