# SGLang003 preserved baseline

Graph-enabled DFlash, exact Red Hat NVFP4 target, FP8 target/draft KV, FlashInfer target attention, Triton draft, page1, prefill1024, three scheduler slots and two actual test requests. Final sampled whole-GPU peak: **69,316,444,160 bytes**. Memory is a qualification constraint, not the optimization score.

Feature smoke passed all four checks. The near128K explicit-thinking plus constrained-JSON checksum passed with122749 prompt tokens,113 generated tokens and active DFlash verification. Both independent capacity requests completed2048 generated tokens after128992/128991 prompt tokens, with33.016seconds of overlapping decode and running gauge>=2. The API window is131072 total tokens per request, including generation.

The counter-based strict overlap audit remains false because SGLang never exported a numeric retraction counter. The pinned source creates that labeled series only on a positive retraction. The complete post-test log snapshot has zero matching retraction/abort warnings; its full metrics snapshot has no instantiated retraction series. Launch-to-stop logs, state identity and post-test process snapshot support one continuous engine epoch. This is conditional source-and-log evidence consistent with no retractions, **not a directly measured numeric zero**. The full starting metrics scrape was not retained for003; filtered telemetry was retained. See compatibility/sglang-retraction-counter.md.

Agentic tuning passed11/12 tasks at both c1 andc2; general_time_order failed. This is a model-answer quality failure, separate from engine API compatibility. The suite is small and does not establish broad accuracy.

Correct natural reasoning v2, c1: assignment7105 interior reasoning tokens/101.797886seconds =69.795163TPS; scheduling3585/64.382423 =55.682900TPS. These use increasing cumulative server token counts strictly inside the reasoning phase, excluding first/last bursts, prefill and final JSON. Both independently checked final answers passed and ended naturally. Speculation-off controls remain pending, so these rates do not establish acceleration.

Hard reasoning v1 tasks all hit16384 output tokens without final answers. They remain diagnostics; the domino case entered a literal repeated-line loop. Do not rank configurations on that case's inflated94TPS full-block average. See research/REASONING-SGLANG003-V1.md.

The primary deliberately stopped this run. Exit-9 during that stop is not an unexpected crash. Original input manifest binds the deployed engine/initial probes; each later speed benchmark has its own full input/code hash manifest and prepared prompts. Both are required to reproduce the later measurements.
