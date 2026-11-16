# Moderate reasoning: SGLang003 and vLLM005

SGLang003 returned correct answers on both tasks. vLLM005 returned a correct scheduling answer at a higher observed reasoning-output rate, but its assignment answer exhausted the 16,384-token cap without a final answer. These are descriptive observations from one run per task; the saved paired comparison remains **unavailable because the cache labels differ**. Raw labels and comparison artifacts are unchanged.

| Task / configuration | Result | Reasoning-interior tokens | Interior seconds | Interior TPS | First512 TPS | Total output tokens |
|---|---|---:|---:|---:|---:|---:|
| Assignment / SGLang003 | pass | 7,105 | 101.80 | 69.80 | 69.56 | 7,158 |
| Assignment / vLLM005 | inconclusive | 16,373 | 145.73 | 112.35 | 104.31 | 16,384 |
| Scheduling / SGLang003 | pass | 3,585 | 64.38 | 55.68 | 56.26 | 3,643 |
| Scheduling / vLLM005 | pass | 5,171 | 55.46 | 93.24 | 99.96 | 5,226 |

On scheduling, vLLM generated 5,171 interior reasoning tokens versus SGLang's 3,585, yet its reasoning interval lasted 55.46 seconds versus 64.38. Whole-response times were 55.96 and 65.08 seconds, respectively; these include prefill/final output and are supporting latency measures, not decode TPS. Both final schedules pass the independent optimality and feasibility oracle.

On assignment, SGLang returned the unique optimum after 7,105 measured interior tokens. vLLM produced 16,373 interior tokens and no final answer. Its 112.35 TPS is an inconclusive-run diagnostic and cannot qualify as successful assignment performance. Private inspection found continued Hungarian-method zero-cover exploration in its tail, not the sustained literal repeated-line loop observed in the earlier SGLang domino case. The exact-line check found no consecutive repeated nonempty line in this vLLM assignment output; that does not certify productive or correct reasoning.

The same prepared messages, 308/268 prompt-token counts, output cap, temperature 0, tokenizer/measurement hashes, and pinned target identity passed comparison checks. Natural output lengths and reasoning paths still differed. These are complete serving-stack observations, not an isolated engine effect. The runs also differ in draft KV dtype, backend/dependency stack, and other serving settings.

## Cache evidence and comparison status

The preserved labels are SGLang `new-moderate-cases-no-radix-cache` and vLLM `new-moderate-cases`. Comparator v002 therefore leaves paired ratios null. Different served model aliases were already allowed through the verified common target-manifest hash chain.

SGLang's archived runtime log explicitly records `disable_radix_cache=True`, and its launched arguments include `--disable-radix-cache`. The launcher recovered from Git commit `ebdb03767554c5c5769055832263b4cd159d3c6f` has SHA256 `72f2c1cbc6aded3fffebb07fc27300995761f43f1955effa58e0c41241abc3cd`; it matches the deployed-input manifest. The newer working copy was not used as historical evidence.

vLLM005 explicitly enables prefix caching. Its speed-run telemetry filters out prefix-cache counters, and the response usage does not provide cached-prompt counts. Missing counters are not evidence of zero hits. A separate post-run full-metrics snapshot showing a lifetime-zero hit counter, together with server continuity/no-reset evidence, could support a cold-cache addendum. Until that evidence is checked, no formal paired speedup is claimed. A speculation-off control is also still required before attributing any speed difference to speculative decoding.

## Constraints and interpretation

The speed runs passed their sampled NVML whole-GPU memory gates: SGLang 69,316,444,160 bytes and vLLM 67,664,019,456 bytes, each below 70,000,000,000. Memory is a hard constraint, not a reason to rank the lower-memory run higher. These are short-context, concurrency-one measurements; they do not establish long-context speed or concurrency-two speed.

Whole-request speculative counters were present on both stacks and are retained in the companion JSON. SGLang's proposed count is nominal configured-width×rounds; vLLM reports proposal and verified counts. None of those counters is attributed to the reasoning block or its windows. Two tasks and one trial per stack are insufficient to establish a general quality advantage or an engine-wide winner.

Evidence: `outputs/ripple-inference/results/comparison-sg003-vllm005-reasoning-c1/`, plus both runs' `reasoning-v2-speed-c1/` directories. The companion JSON retains exact metrics, window summaries, hash evidence, raw acceptance metadata, and the unchanged comparison blocker.
