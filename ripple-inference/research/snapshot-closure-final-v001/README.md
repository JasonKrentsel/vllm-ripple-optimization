# Final validation snapshot closure

The collector verifies the final controller's `files` source-lock mapping relative to the deployment root and includes its package before final heldout traffic. An absent package is optional; a present package with a missing or mismatched dependency refuses collection. This is a new input epoch, not a rewrite of historical snapshots.

Nine actual CLI tests passed: the eight prior closure/refusal cases plus a final-controller lock referencing a root-level non-glob dependency. The final controller and its complete source lock still require their own reviewed exact-byte deployment before this snapshot is selected for validation.
