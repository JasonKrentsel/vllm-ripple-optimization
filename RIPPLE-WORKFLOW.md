# Ripple checkpoint and execution rules

The owner most recently resumed steps 1-5 at 2026-11-17 05:50 UTC and then explicitly relaxed the schedule. Follow the current goal state: the original 07:09:59 UTC timestamp is a historical planning reference, not a cutoff for rushing comparisons or validation.

This checkout is the canonical local source repository. Work under `ripple-inference/` for experiments and modify vLLM core only when a measured hypothesis warrants it. Preserve the recorded baseline and immutable run inputs. The user authorized a second pod and delegated experiment management on November 17 UTC. Root owns pod A and account-level provisioning; the explicitly assigned pod B agent owns that pod's server lifecycle and benchmarks. Never run two independent benchmark owners on one GPU.

## Branches, worktrees, and promotion

`main` is the reviewed integration branch. Root alone merges into it. Each experiment owner uses a distinct branch and linked worktree under `outputs/worktrees/`: `experiment/pod-a-prefill`, `experiment/pod-b-speculation`, and `analysis/fp8-profile`. Worktrees share Git objects but have independent files and indexes. Local `core.longpaths=true` is required on Windows for archived nested request paths.

Commit and push experiment evidence on its branch, including failures. Do not amend or force-push published experiment commits. Preserve baseline/candidate tags. Record the exact tested source commit, immutable deployed-input hashes, model/dependency pins, hardware identity, launch configuration, and result paths.

Merge reviewed branches with `--no-ff` so the experiment boundary remains visible. Evidence-only merges may retain rejected candidates clearly labeled as rejected; they must not change the recommended configuration. Promote a candidate only with measured output-speed improvement for its declared workload, passing correctness/features, sampled whole-device memory below 70,000,000,000 bytes, and independent concurrent 128K capacity validation. Update the README and recommendation together with the supporting evidence. Mixed results require workload-specific recommendations, not a universal winner claim. Validate combined changes before promoting their combination.

Each pod first runs its own matching control; do not rank configurations from raw cross-machine TPS. Root reviews diffs, provenance, and secrets before merging and pushing `main`. Other agents must not edit the canonical main worktree or another owner's worktree. Synchronize shared harness changes through reviewed commits, never by silently overwriting live benchmark inputs.

On resumption, read `ripple-inference/GOAL.md` and `ripple-inference/goal-state.json` first. Save and push after each completed experiment and at least every 30 minutes when there are new artifacts. Capture a failed experiment too. Read source and target state before syncing; never overwrite newer local evidence with stale pod copies. Do not delete or amend historical results to make a comparison pass.

Before every push: review the diff, check secrets including inside input archives, exclude weights/wheels/raw profiler binaries, preserve model/environment hashes and distinguish source-supported from runtime-tested claims. Use `scripts/checkpoint.ps1 -Message 'Describe the measured change'` after review. Confirm the remote remains private. GitHub Actions stay disabled unless explicitly needed and reviewed.

No standalone scheduled job is required: checkpoints are part of active experiment work. Paused means no optimization runs. A running rented pod continues billing independently of goal status.


Experiment code, analysis, and checkpoint commits produced during this agent session are AI-assisted work. Published history stays immutable; future agent commits include a Co-authored-by: Codex trailer. Human use of the checkpoint helper does not automatically imply agent authorship.
