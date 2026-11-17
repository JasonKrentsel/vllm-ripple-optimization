# Stop the copied cold-launch guard

Use `cold_stop.py` for this launch; the existing repository `stop_run.py` intentionally recognizes a different guard/config path pair and should remain unchanged. `cold_launch.py` and `pins.json` remain frozen.

```bash
/workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python \
  /workspace/ripple-opt/cold-serving-launch-v001/cold_stop.py --timeout 45
```

The helper reads the exact pinned cold root, preflight and launch receipt, checks copied guard/config hashes and run identity, requires the live `/proc/PID/cmdline` to equal the exact recorded Python/guard/config argument array, and verifies the state file's supervisor PID/run ID. It opens a Linux pidfd and rechecks process start ticks, arguments, state and frozen evidence before sending SIGTERM **through that pidfd only**. This prevents a PID-reuse race from signaling a replacement process. It never searches process names, signals process groups or falls back to an unverified PID kill.

The guard's existing cleanup owns engine shutdown. The stop helper waits up to the requested bound (maximum 60 seconds); a timeout is a failure report with no automatic escalation. An already exited/zombie guard is a successful no-op. Missing startup state while a guard is alive is a refusal: inspect or wait for state before retrying. Absence of a guard does not by itself prove every engine allocation is gone; inspect final state and existing telemetry after stopping.

Seven CPU tests cover valid pidfd-only signaling, unrelated command/PID reuse, identity changes during pidfd open, state mismatch, frozen config tampering, already-exited behavior and timeout without escalation. No process was signaled during these mocked tests.

Preflight remains intentionally strict about compiler variables: original provenance recorded only PATH. An actual inherited `CC`, `CXX`, CUDA path or other recorded compiler-variable difference correctly refuses launch and requires review; do not suppress the check silently.
