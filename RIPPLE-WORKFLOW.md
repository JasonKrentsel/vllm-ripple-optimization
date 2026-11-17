# Ripple checkpoint and execution rules

The owner resumed the optimization goal at 2026-11-17 03:04 UTC. Follow the current goal state and original 07:09:59 UTC deadline.

This checkout is the canonical local source repository. Work under `ripple-inference/` for experiments and modify vLLM core only when a measured hypothesis warrants it. Preserve the recorded baseline and immutable run inputs. Primary agent owns all remote lifecycle and GPU scheduling; subagents require assigned file ownership.

On resumption, read `ripple-inference/GOAL.md` and `ripple-inference/goal-state.json` first. Save and push after each completed experiment and at least every 30 minutes when there are new artifacts. Capture a failed experiment too. Read source and target state before syncing; never overwrite newer local evidence with stale pod copies. Do not delete or amend historical results to make a comparison pass.

Before every push: review the diff, check secrets including inside input archives, exclude weights/wheels/raw profiler binaries, preserve model/environment hashes and distinguish source-supported from runtime-tested claims. Use `scripts/checkpoint.ps1 -Message 'Describe the measured change'` after review. Confirm the remote remains private. GitHub Actions stay disabled unless explicitly needed and reviewed.

No standalone scheduled job is required: checkpoints are part of active experiment work. Paused means no optimization runs. A running rented pod continues billing independently of goal status.

