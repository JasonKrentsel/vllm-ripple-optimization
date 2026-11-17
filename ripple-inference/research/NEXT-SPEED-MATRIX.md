# Next bounded general/code output-speed sweep

Use the frozen `speed-bench/run_speed.py`; no new harness is required. Optimize measured output TPS with correctness, required features, overlapping concurrency, and 70,000,000,000-byte NVML memory as qualification gates. Prioritize the validated DFlash configuration, then use the no-spec control on representative successful cases to test whether its reasoning advantage carries over.

## Existing workload and measurement coverage

| Category | Natural useful output | Correctness gate | Default output cap |
|---|---|---|---:|
| General | Normalize 96 shuffled catalog records into exact sorted CSV | Exact values/order/format | 4,096 |
| Coding | Generate one module implementing four utility repairs | Execute 80 deterministic tests in the restricted worker | 8,192 |

These speed cases measure generated output. The coding case is a single response with executable validation; it is not a replacement for the existing multi-turn tool-loop/agentic suite. General/coding primary speed is cumulative output-token throughput after the first burst, including generated reasoning and final content. Reasoning-category primary speed remains reasoning-interior-only.

The full inventory is **16 groups and 24 requests per serving configuration**: two categories × four context buckets×concurrency 1/2. The context buckets are short, 8K, 32K prompt targets, and 128K total context. With default caps the near-limit prompt targets are 126,848 tokens for general and 122,752 for coding, each reserving its output cap plus 128 tokens below the 131,072 total window. Concurrency-two lanes have independent prefixes. Long padding measures context-length speed; it is not a long-document retrieval-quality test.

## Staged execution budget

Treat these as bounded scheduling allocations, not measured runtime predictions. Preserve truncations/timeouts as inconclusive results. If a stage consumes its allocation, finish the active bounded group and defer later groups; do not drop slow or failed cases from reporting.

| Stage | Category/context/concurrency | Groups / requests | Suggested allocation on DFlash | Per-request timeout |
|---|---|---:|---:|---:|
| 1 | Both categories, short, c1 | 2 /2 | 10 minutes | 420 seconds |
| 2 | Both categories, short, c2 | 2 /4 | 15 minutes | 600 seconds |
| 3 | Both categories, 8K then 32K, c2 | 4 /8 | 25 minutes | 600 seconds |
| 4 | Both categories, 128K, c2 | 2 /4 | 20 minutes | 900 seconds |
| Fill gaps | Both categories, 8K/32K/128K, c1 | 6 /6 | Only if earlier results justify it | 600/900 seconds |

Start with stages 1–2. A single successful short-context general and coding pair at c1/c2 is more useful than launching the entire matrix before knowing whether both natural tasks finish correctly. The first four stages cover 10 groups / 18 requests in a 70-minute allocation. Once they pass, repeat the two most representative successful groups on the no-spec control using identical prepared inputs; allow 20–30 minutes because its measured c1 reasoning rate is about 29 TPS, while its code/general and c2 speeds remain unknown. Do not assume a c2 rate from c1.

If a natural case hits its cap, preserve it and prepare a separate version with a larger reserve on both compared configurations. Do not turn it into forced continuation or silently change one side. At 128K, changing the output cap also changes the prompt target. A short correct output under the 512-token speed window is a valid correctness result but cannot qualify the sustained-window metric.

## Commands and safeguards

Common arguments, with actual existing endpoint and fresh output paths supplied by the primary agent:

```text
python speed-bench/run_speed.py --engine vllm --base-url http://127.0.0.1:8000 --model ripple --api-key-env VLLM_API_KEY --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 --categories general,coding --contexts short --concurrencies 1 --max-cases 2 --timeout 420 --cache-label matched-new-speed-fixtures --server-manifest SERVER_INPUTS --output NEW_OUTPUT
```

Stage 2 changes only concurrency to 2 and timeout to 600. Run stage 3 as two invocations, each with one context (`8k`, then `32k`), concurrency 2 and `--max-cases 2`. Stage 4 uses `128k`, concurrency 2 and timeout 900. Keep temperature 0 and natural EOS; do not pass `--force-length`.

For the paired configuration use `--prepared FIRST_RUN/prepared-cases.json` plus the same category/context/concurrency selection, cache label, caps, and measurement settings. Record the correct server manifest on each side. Prepared inputs can be created beforehand with `--prepare-only`, using the installed tokenizer without downloading weights. Do not regenerate different fixtures for the second side.

Capture full prefix-cache metrics immediately before and after every invocation. A matching label alone does not establish equivalent cache state. Run each fresh fixture once per fresh cache condition or document/reset cache state using the already validated engine procedure; do not mix warm repeats with cold first runs. Keep the supervisor memory guard active, preserve full telemetry, and require positive measured phase overlap for c2. A failed overlap gate is not solved by adding the individual rates.

Record single-request and aggregate c2 output TPS, first 512 window TPS, natural output length, correctness, truncation, phase overlap, whole-request speculative counters, and memory gate. TTFT and task wall time remain supporting metrics. Reserve profiling for the first successful general/code case showing an actual output-speed deficit; profiled requests stay excluded from speed rankings.
