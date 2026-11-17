# Ripple inference experiments

Reproducible deployment and benchmark history for one RTX PRO 6000 Blackwell SM120 GPU. Target: RedHatAI/Ripple-65B-Preview-NVFP4, FP8 target KV, speculative decoding, structured output, tool calls, streaming, and at least two concurrent independent 131072-token contexts under 70,000,000,000 bytes of GPU memory.

Status at 2026-11-17 01:30 UTC: controlled optimization is active, with a deadline of 07:09:59 UTC. **Output tokens per second is the objective. Memory is a pass/fail constraint, not a score.** Long natural reasoning is measured inside the reasoning phase using cumulative server token counts; prefill and final answers are excluded.

| Experiment | Evidence | Disposition |
|---|---|---|
| vLLM004/005 | Required features and two independent near128K requests passed with zero measured preemptions. Correct scheduling reasoning93.24 tokens/s in005. | Preserved baseline;004 historical recorded peak68.416GB,005 peak68.251GB |
| vLLM006 no speculation | Same scheduling task correct at29.40 reasoning tokens/s;67.984GB peak | Matched control establishes3.172x reasoning TPS for DFlash005 on this case |
| SGLang003 | Required features, native reasoning+JSON, and two near128K requests passed. Correct scheduling55.68 reasoning tokens/s;11/12 agentic tuning tasks at c1 and c2;69.316GB peak | Compatible fallback; no-retraction evidence is conditional source/log evidence, not a present numeric-zero counter |
| SGLang XQA004 | Only1/4 required feature probes passed | Rejected configuration; baseline003 retained |
| vLLM009 draft15 | Features and simultaneous128K capacity passed; correct scheduling93.28 reasoning tokens/s;68.345GB peak | Tied baseline on the qualifying case; no promotion |
| vLLM010 FlashInfer B12x | Features passed; correct scheduling90.10 reasoning tokens/s;67.331GB peak | No speed improvement on qualifying case; long-capacity gate not run |
| vLLM011 native B12x | Four feature probes passed; correct scheduling84.53 reasoning tokens/s;67.352GB peak | Slower than baseline; no promotion |
| vLLM012 FP8 draft weights | Four features and simultaneous128K capacity passed with zero measured preemptions; correct scheduling97.12 reasoning tokens/s with byte-identical005 answer;68.334GB final peak | Promising4.16% gain; repeatability, broader and held-out speed checks pending |
| vLLM013 optional reasoning/JSON parser | Ordinary features, natural long reasoning followed by strict JSON, and near128K checksum reasoning/JSON all passed with active speculation | Feature-only trial; ordinary tools retained, explicit prefilled tools excluded; no speed ranking |

The3.172x claim is one matched, independently correct scheduling problem, with thousands of reasoning tokens on each side. A harder assignment problem hit the16K output cap on vLLM005/006/009/010 and remains unqualified despite reported diagnostic rates. No universal engine winner is established. The initial cross-engine formal comparison remains unavailable because its cache labels differ; descriptive numbers are retained without silently rewriting metadata. SGLang and vLLM differ in draft KV precision/window and dependency stacks.

The reviewed `bench-v3-r2` agentic harness passed46 CPU tests locally and in the pinned environment. Its first live tuning run is active. It separates generation spans from tool/wall time and rejects invalid token accounting. Profiling007/008 found98.65% GPU activity coverage in interior cycles, with target NVFP4 MLP GEMMs48.30% of kernel duration; this motivated the backend trials. Profiled traffic never enters performance rankings.

The user's earlier disposable server is not the reference deployment. The new pinned baseline and every accepted/rejected candidate are preserved with source/build pins, exact input snapshots and Git history. Mutable tags such as `nightly` are discovery inputs only. The portable requested-memory reference is66,794,182,411 bytes; see `research/PORTABLE-MEMORY-BUDGET.md` before deriving a fraction for another GPU. The96GB measurements do not prove reliability or speed on an actual72GB card.

Fresh online and offline environments restored all199 exact package versions and metadata. The4.19GB wheel archive is also copied locally and all199 hashes reverified. Offline restoration used an empty UV cache, no index and library offline mode; this container denied network-namespace isolation, so it is not an OS-enforced offline proof. Fresh cold GPU serving remains pending. Rebuilding requires supported NVIDIA hardware/driver and the recorded model/package/container artifacts or mirrors. Large weights, wheels, secrets and raw profiler traces are excluded from Git; manifests and measured results belong in Git. Historical004 guard memory used the recorded NVML-used field; current guards take the maximum of used and total-minus-free. All memory peaks are sampled, not allocation-level hard-cap proof.
