# Independent Docker deployment review

Cleared the reviewed Dockerfile/Compose/container-wrapper source for handoff, with validation limits below. `SOURCE-HASHES.json` records the exact copied files, including entrypoint `b2fac1cd5d07ea7b685fc37e2b524d01db809bf41c6594174df80c4d374eab6b` and healthcheck `b730ad76f0c454203a8c5014a99a4547b03db7ca4a4c3f8c4945502762440a4c`. Main was read-only throughout this review; tests ran against byte-identical copies in this worktree.

The image materializes the frozen319-file runtime and199-package environment at their original absolute paths. Build helpers perform no GPU inventory. Runtime preparation reuses the pinned portable launcher with actual CUDA byte-budget sizing, then `execv`s the unchanged memory guard in the foreground. Its process-group termination remains active. `init:true` and45seconds stop grace accommodate the guard's20-second TERM and10-second KILL waits. Restart is disabled, avoiding a memory/preflight crash loop.

Only models, generated caches, runs, deployment records and secrets are volume-mounted. Runtime source and the venv remain image-owned, so an old volume cannot mask them on image replacement. The root's public base-image metadata inspection also reports no inherited volumes. Docker-specific ignore rules allow the explicit COPY sources and exclude unrelated repository evidence and bytecode.

Two concrete review findings were fixed before clearance: the frozen model restorer uses common `.partial` filenames, requiring a shared-volume writer lock; persistent `current.json` could otherwise refer to an old process during bootstrap. The new nonblocking `flock` is acquired before changing the pointer or downloading; its descriptor is marked inheritable and held through guard exec. The current pointer is cleared before restoration and only published after successful preparation. A second owner refuses without altering the first owner's marker or starting downloads. Old run/config evidence is retained.

Host networking preserves the unchanged private127.0.0.1 listener. One NVIDIA device ID is requested with `capabilities:[gpu]`, without an incompatible `count` field. The official [GPU Compose documentation](https://docs.docker.com/compose/how-tos/gpu-support/) and [service specification](https://docs.docker.com/reference/compose-file/services/) support these settings. Health checks use saved guard state, live PIDs and authenticated `/v1/models`; they do not generate inference. The guide now gives container-shell variables for the separate feature/capacity checks.

Independent validation completed:

- Six author CPU tests rerun: all pass in0.144s. They cover foreground exec ordering, persisted configs, restore failure, invalid profile, authenticated readiness and dead/over-budget guard refusal.
- Three additional reviewer tests: all pass in0.053s. A second lock owner cannot clear the pointer/download/launch; interrupted restoration removes stale readiness while preserving old configs; pin failure precedes state mutation or downloads.
- Both `standard` and `fair` profiles independently parsed by official standalone Compose v2.40.3, binary SHA256 `4c864dd7f879dd40366e087e68a8a02cbcf018be0128867b13369898e67e1532`. Normalized results differ only in `RIPPLE_PROFILE`; five intended mounts, one GPU, host network, restart policy and stop grace are retained.
- Dockerfile shell RUN blocks pass Git Bash `bash -n`. JSON-form instructions parse; wrapper source parses with Python3.12 syntax rules.

Docker/Podman Engine are unavailable locally; WSL reports not installed. Linux `flock`, exec, signal and GPU operations are mocked in the CPU tests. Compose configuration parsing and shell syntax checks are real, but **an actual Docker build, Linux container lifecycle and72GB GPU execution have not been performed here**. This review neither restarts optimization nor changes any live deployment.
