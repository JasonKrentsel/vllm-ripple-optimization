# Keep the GPU memory guard outside profiler liveness

**Preferred arrangement: `nsys → existing serve_guarded.py → actual engine`.** Do not use `serve_guarded.py → nsys → engine`. No new process supervisor, HTTP endpoint, engine patch or CPU-resource change is needed.

The inspected `outputs/ripple-inference/scripts/serve_guarded.py` calls `Popen(cfg['command'], start_new_session=True)`, saves that process as `server_pid`, samples NVML while `proc.poll() is None`, and signals `killpg(proc.pid)` during shutdown. If `cfg.command` starts Nsight, those checks own the profiler PID rather than the server. `capture-range-end=stop-shutdown --kill=none` can therefore leave a live GPU server after the sampling loop exits. The earlier profiling-plan example was unsafe for that nesting and has been corrected.

## Minimal launch/control design

1. Create a new profile experiment config with the selected baseline's actual engine command plus its supported profiler option. Preserve memory70GB, sampling cadence, model/backend/cache/graph settings, and private loopback binding. Do not replace `cfg.command` with Nsight.
2. Launch `nsys profile ... EXISTING_GUARD_PYTHON /workspace/ripple-opt/serve_guarded.py /workspace/ripple-opt/PROFILE-ID.json`. Use a persistent log file for stdout/stderr, so wrapper termination cannot close a pipe and provoke a `BrokenPipeError` in the guard's periodic `print`.
3. Use `--capture-range=cudaProfilerApi --capture-range-end=stop --wait=all --kill=none`. `stop` ends the capture but leaves the session/application running. `--wait=all` documents waiting for the application and re-parented descendants. Do not use a duration timeout to kill the profiler as a substitute for owned engine shutdown.
4. Read the normal run state: `supervisor_pid` must identify `serve_guarded.py PROFILE-ID.json`; `server_pid` must identify the actual engine launcher, not `nsys`. Confirm NVML samples continue after `cudaProfilerStop` and the engine remains responsive. Verify the GPU worker is present in the process-tree trace; `start_new_session=True` changes its session/process group, not its parent-child ancestry.
5. End the dedicated profile run via the existing `stop_run.py PROFILE-ID`. That script validates the guard's command line before signaling it. The guard terminates its owned engine group and writes final state. Then wait for Nsight export; preserve report and telemetry. Do not kill the outer group first, and do not kill arbitrary GPU PIDs to make export finish.

This order preserves the existing guard's ownership model even if Nsight unexpectedly exits. Normal Linux parent exit alone does not terminate the guard; no parent-death signal is installed by the inspected scripts. A profiler failure may leave the **guarded** server running, which the primary can stop through the same validated `stop_run.py` path. Verify actual runtime behavior before treating the first profiled run as valid.

If immediate report export while keeping the server is essential, `stop-shutdown --kill=none` is an option **only with Nsight outside the guard**, durable logging, and a post-exit check that the recorded guard PID and telemetry remain live. The simpler preferred workflow exports after owned teardown and avoids depending on that exception.

## Why `stop --wait=all` inside the guard is weaker

The [archived Nsight2026.1 guide](https://archive.docs.nvidia.com/nsight-systems/2026.1/UserGuide/index.html) says `capture-range-end=stop` stops collection and leaves the target running, while `--wait=primary|all` waits for application termination. These options support the expected normal lifecycle. They do not make the profiler PID an unconditional proxy for engine liveness: profiler errors, external signals, or session shutdown can still end it first. With the current guard's loop and cleanup condition, such an early exit would again stop sampling. Therefore changing only the flag inside `cfg.command` is not the strongest design for this requirement.

## Evidence and acceptance

The same NVIDIA guide states CUDA process-tree tracing includes the target and its children; verify worker capture in this deployment rather than assuming a useful trace. Its2026.1 `--wait` and `--capture-range-end` tables were inspected from the locally saved archived HTML. The launch-order change itself has not been executed by this research agent.

Accept the first profile trial only after checking: real engine PID/group ownership; continued sampling after capture stop; no memory violation; correct bounded capture; clean owned teardown; final state and report present. Keep the unprofiled baseline as the performance result. Profiling artifacts diagnose it and never replace uninstrumented output-token/second measurements.
