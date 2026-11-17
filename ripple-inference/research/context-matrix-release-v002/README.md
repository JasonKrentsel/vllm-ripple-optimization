# Context matrix release v002

Use `context-sweep-v002.tar`; retain the earlier v001 archive as pre-execution review history. This release adds strict integer result validation after the unchanged isolated worker. Integer-valued floats and Boolean zero values are rejected. All six CPU tests pass, including those regressions. No GPU inference was performed during package development.

The source lock and archive hashes are recorded in `release-manifest.json`. Extract into the isolated deployment root and verify the published lock hash before preparing or running inputs. If an earlier CPU preparation exists, preserve it and produce a fresh audit under the corrected source closure; the actual payload generator is unchanged.

The prepared seed controls fixture generation only. Sampling is temperature zero without an explicit sampling seed, matching the frozen transport. Context is part of the fixture seed, so facts differ across the four context buckets. This supports matched configuration comparisons within each bucket; it is not a pure experiment that holds the exact task facts constant while varying context length. C1 lane zero and C2 lane zero within a bucket are identical. Natural output length can differ across configurations and must remain visible in comparisons.

All 16 groups are intended for both configurations. A correct response shorter than the frozen 512-token measurement window remains a quality pass with insufficient sustained-speed coverage. Capped or incorrect responses remain unqualified. Request-level speculative counters do not establish phase-specific acceptance.
