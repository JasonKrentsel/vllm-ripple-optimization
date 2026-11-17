# Same-pod width15 bridge

023 changes reference016's speculative width from7 to15 and adds graph32 coverage. Target format, FP8 target KV, FP8 per-channel draft weights, BF16 draft KV, memory fraction, batch budget and environment remain fixed. This establishes a pod A control for the following draft-attention backend trial; cross-pod raw TPS is not the comparison.

All four ordinary feature probes passed. Qualifying observed rates were general C1 **268.246 output TPS**, general C2 **436.345 aggregate**, short reasoning C1 **99.223 reasoning TPS**, and coding C2 **263.739 aggregate** (133.712/135.535 per lane). Code C1 exhausted its8192-token output limit and is **inconclusive**, not a successful speed result. Both long reasoning requests finished correctly in the cold and exact-replay stages: **91.665 cold /151.417 replay aggregate reasoning TPS**. These are finite workload observations, not universal averages; output trajectories and overlap differ between configurations.

The separate capacity gate passed with128,992 and128,991 prompt tokens plus2048 generated tokens each, **10.564208 seconds** of output overlap,39 correlated samples with two running requests and zero measured preemptions. The capacity fixture's retrieval-answer field is false; it is a forced-capacity proof, not a quality test. Correct natural long reasoning is recorded separately above, and fresh distributed held-out retrieval remains pending.

Final sampled whole-device peak was **68,336,484,352 bytes**. The owned server stopped normally with exit0. The immutable downloaded archive `023-final.tar.gz` has SHA256 `1e5308ec987482ae7a61b6aff66214d64a58cafa00519b1e3a3d041234615225`; actual private-key-content scanning of all run files, including uncompressed input TARs, found no API credential. The original run files and failed code gate remain unchanged.

Keep this as a measured control and scoped candidate. Independent comparison against016 is being recorded separately. It has not run the full real-agentic matrix, reasoning32K/C2 short matrix or final held-out suites, so it is not a completed final deployment validation.
