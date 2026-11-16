# Ripple inference experiments

Reproducible deployment and benchmark history for one RTX PRO 6000 Blackwell SM120 GPU. Target: RedHatAI/Ripple-65B-Preview-NVFP4, FP8 target KV, speculative decoding, structured output, tool calls, streaming, and at least two concurrent independent 131072-token contexts under 70,000,000,000 bytes of GPU memory.

Status: compatibility audit and environment preparation. No baseline performance is claimed yet.

The user's earlier server is not the reference deployment. A new pinned nightly baseline will be measured here, then retained alongside candidate configurations. Each accepted or rejected experiment records source/build pins and a Git commit. Mutable tags such as `nightly` are discovery inputs only; reproducible environments use immutable wheel URLs, dependency hashes, image digests and model revisions.

Rebuilding requires the supported NVIDIA driver/hardware and access to the recorded model/package/container artifacts or an archived mirror. Code and lockfiles alone do not guarantee that upstream binaries remain available forever. Large weights, wheels, secrets and raw profiler traces are excluded from Git; manifests and compact measured results belong in Git.
