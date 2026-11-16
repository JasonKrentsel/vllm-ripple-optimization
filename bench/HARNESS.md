# Ripple agentic benchmark harness

Prepared November 16, 2026. Implementation: `work/bench/` in this workspace. The harness does not modify or launch inference servers. The primary agent owns deployment and GPU scheduling.

## Quick start on the pod

Copy `ripple_bench.py`, `fixtures.py`, `tool_worker.py`, `telemetry.py`, and `long_context.py` into one directory, plus `compare_runs.py` and `test_harness.py` for analysis and tests. Run in the candidate Python environment. HTTP transport, tool execution, telemetry, and smoke checks use the Python standard library. Long-context scenarios additionally need `transformers` and the already downloaded local tokenizer; tokenizer loading uses `local_files_only=True` and does not download weights or execute remote tokenizer code.

Use a fresh output directory per invocation. API credentials are read only from the named environment variable and are not written into requests or manifests.

```bash
python ripple_bench.py smoke \
  --base-url http://127.0.0.1:8001 --model ripple \
  --api-key-env VLLM_API_KEY --output runs/candidate-001/smoke

python ripple_bench.py bench \
  --base-url http://127.0.0.1:8001 --model ripple \
  --api-key-env VLLM_API_KEY --label vllm-dflash-on \
  --split tuning --repeats 3 --concurrency 1 --max-tokens 3072 \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --output runs/candidate-001/tuning-c1

python ripple_bench.py bench \
  --base-url http://127.0.0.1:8001 --model ripple \
  --api-key-env VLLM_API_KEY --label vllm-dflash-on \
  --split heldout --repeats 3 --concurrency 2 --max-tokens 3072 \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --output runs/candidate-001/heldout-c2

python ripple_bench.py capacity \
  --base-url http://127.0.0.1:8001 --model ripple \
  --api-key-env VLLM_API_KEY --concurrency 2 --context-tokens 131072 \
  --max-tokens 2048 --memory-limit-bytes 70000000000 \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --output runs/candidate-001/capacity-128k-c2

python ripple_bench.py long-quality \
  --base-url http://127.0.0.1:8001 --model ripple \
  --api-key-env VLLM_API_KEY --concurrency 2 --context-tokens 131072 \
  --max-tokens 2048 --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --output runs/candidate-001/long-quality
```

Omit `--api-key-env` only for an endpoint deliberately configured without authentication. Set `--base-url` to either the server origin or its `/v1` URL. `--timeout` defaults to 1800 seconds per response; `--max-turns` defaults to eight. Workload count is bounded by the selected tasks and repeats. The primary agent must enforce the experiment's overall wall-time budget. The harness does not stop the server.

## What is verified

The smoke lane checks a natural streaming answer; strict JSON-schema output with nested objects, required fields, enums, array length, and no additional fields; schema enforcement against a conflicting plain-text request; and an actual arithmetic tool invocation whose result is returned to the model in a second turn. Reasoning fragments and tool argument fragments are retained and reconstructed. The benchmark lane adds deterministic general/reasoning exercises and coding agents that read, edit, and test real files.

Coding tasks run in fresh task directories. Tools expose only the assigned file and a fixed test suite. Generated Python is checked against an AST allowlist, run in an isolated interpreter with limited builtins, and receives CPU/address-space limits on Linux plus a parent timeout. Imports, attribute access, arbitrary file paths, shell commands, and arbitrary tool names are rejected. This is a deliberately constrained exercise environment, not a general hostile-code sandbox or a full SWE-bench/TerminalBench implementation.

Coding success requires actual read/write/test calls, a completed assistant answer, and independently rerun passing tests. The held-out interval-merging task checks that inputs were not mutated. Additional fixed tasks can be supplied as a JSON list with `--tasks-file`; use the task dictionaries in `fixtures.py` as the schema.

## Long-context acceptance

Each request uses a different fixed seed and independently generated archive. Three retrieval keys are placed near the beginning, middle, and end. The existing tokenizer and chat template size the complete request. The prompt budget is `131072 - max_tokens - 32`, leaving 32 tokens for small server-template differences. Server-reported prompt usage must remain within 256 tokens of the target and within the reserved generation budget.

`capacity` synchronizes client starts and requests exactly the reserved output length using vLLM's nonstandard `min_tokens` and `ignore_eos` fields. It requires two overlapping observed output intervals and a sampled running-request gauge of at least two. Merely submitting two requests, or keeping one queued, does not pass. Forced-length output is a capacity stress scenario, not a natural-answer quality benchmark.

`long-quality` uses the same archive construction without forced-length generation and checks all three retrieved keys in natural completed answers. It does not require overlapping decode intervals because short natural answers may finish before another request's prefill completes.

If capacity requests succeed but output intervals do not overlap, concurrency proof is inconclusive, not proof that the engine is incompatible. Increase the reserved output length within the 128K total budget or separately test warm continuations of the two independent archives. Label those as warm-prefix results. Do not claim a cold long-prefill concurrency result from them.

## Metric interpretation

Every request saves its exact payload, timestamped raw SSE events, reconstructed response, usage, finish reason, and errors. Streaming chunks are never counted as tokens. The primary output-token count comes from server `usage.completion_tokens`; a missing usage field remains missing. Optional text re-tokenization reports reasoning and final text separately but excludes hidden delimiters/tool serialization and is not assumed additive to server usage.

First-output, first-reasoning, first-final-content, and first-tool-fragment times are client-observed delta arrival times. A fully reconstructed tool call is ready at the end of its response. `generation_span_normalized_tps` is `(completion_tokens - 1) / (last_output_delta - first_output_delta)` and is explicitly an estimate under bursty speculative streaming. Maximum chunk gap is not a per-token ITL percentile. Aggregate completion tokens per second and successful tasks per second use the whole workload wall time; failed tasks remain in the denominator and are reported.

The experimental vLLM `metrics.speculative_decoding` object is retained when present in the final usage chunk. Enable the inspected version's `--per-request-spec-decode-metrics summary` or `detailed` on the candidate if available. Preserve `num_spec_steps`, `num_draft_tokens`, `num_verified_draft_tokens`, `num_accepted_draft_tokens`, and histogram. The denominator for acceptance rate is all proposed draft tokens; mean acceptance length includes a bonus token, `1 + accepted / steps`. Missing metrics are unverified, never assumed zero or inferred from speed. [Pinned vLLM metric definitions](https://github.com/vllm-project/vllm/blob/78aa0f15f7f8d4a4b550503b07069188a6bef10f/docs/features/speculative_decoding/acceptance_metrics.md).

Telemetry samples whole-device `nvidia-smi` memory and selected `/metrics` counters. `sampled_peak_gpu_memory_bytes` is not an allocation-level high-water mark: brief peaks can be missed. Supplement it with the engine's allocation accounting and the primary agent's memory watchdog. No unavailable telemetry value is converted to zero. Counter deltas require an otherwise idle endpoint, and counter reset is reported. The harness never kills a baseline or changes GPU limits.

## Comparison protocol

1. Preserve the baseline environment, launch command, model/tokenizer revision, parsers, and template before testing.
2. Run the same smoke, tuning, and held-out fixture set against speculation off and on. Match temperature, template, endpoint transport, token budgets, concurrency, and test tools. Capture complete effective server arguments separately.
3. Warm the exact candidate/shapes before timing. The harness does not clear prefix/compile caches or automatically launch warmups. Treat cache preparation as an explicit, logged experiment condition.
4. Run one GPU experiment at a time. Client concurrency within that experiment is intentional. Parallel subagent research must not launch competing GPU jobs.
5. Keep task success, useful-task duration, and memory alongside speed. A faster failed answer does not win. Three repeats on this small suite are an initial signal, not a reliable p99 estimate or comprehensive quality evaluation.
6. Use the held-out split only after selecting candidates. Keep rejected configurations and raw artifacts.

`python compare_runs.py runs/baseline/tuning-c1 runs/candidate/tuning-c1 --output comparison.json` creates category-level success/latency comparisons and sums draft counters before calculating acceptance. It reports metric coverage and zero-step requests. A speedup is withheld when recorded client configurations differ. Successful-pair speedups are accompanied by overall success rates so a candidate cannot hide failed tasks by dropping them. Server configuration equivalence and cold/warm cache state still require the primary experiment manifest.

## Local validation

Nine local tests passed on Python 3.15: complete mocked streaming smoke flow, fragmented tools and usage/speculation metrics, SSE multiline framing, error artifact persistence, real isolated worker execution, file-path escape rejection, prohibited Python constructs, mutation detection, Prometheus label parsing, and deterministic long-context sizing/independence (some checks share test methods). Network access is mocked in tests; these tests do not establish any live model capability. Run `python -m unittest discover -s . -p test_harness.py -v` after copying the files.

No live endpoint has been benchmarked by this subagent. The primary agent owns live results and deployment acceptance.
