# Profile-only workload controller

Run only against an existing private profile server launched as **outer Nsight → existing memory guard → actual engine**, using its recorded profile configuration. This tool never launches, stops or reconfigures a server. The primary agent owns all remote execution. Existing whole-GPU sampled monitoring must remain active throughout.

`profile_workload.py` imports the frozen bench-v2 `Client` after verifying the exact SHA256 of `ripple_bench.py` and `engine_metrics.py`. It selects one concurrency-one group from the frozen reasoning-v2 `prepared-cases.json`; a unique task ID is also accepted. Messages and sampling/stream settings match the frozen speed runner. The only optional workload change is an explicitly recorded `--max-output-tokens` override. It does not add a seed, forced length, response_format, prompt padding, or a minimum completion length.

```bash
python profile_workload.py \
  --engine vllm --base-url http://127.0.0.1:8000 --model ripple \
  --api-key-env VLLM_API_KEY --bench-dir /workspace/ripple-opt/bench-v2 \
  --prepared /PATH/TO/FROZEN/prepared-cases.json \
  --case-id reasoning_v2_assignment_6x6-short-c1-r0 \
  --granularity graph --output /PATH/TO/NEW/profile-control
```

Use `--granularity node` for16 engine steps instead of graph mode's64. This flag controls the API body, not Nsight itself; the outer launch must select the matching graph granularity. For SGLang select its engine/base URL/model alias; if the server has a distinct admin key, supply its environment-variable name via `--profile-api-key-env`. Credentials are never CLI values. Literal HTTP loopback IPs only; redirects and environment proxies are disabled for both control and the unchanged generation Client.

One generation thread writes normal frozen Client artifacts. The controller tails its flushed `stream.jsonl` without counting chunks as tokens. After a valid cumulative completion count reaches512 while reasoning has been observed and final output/finish has not appeared, it sends authenticated `/start_profile`. vLLM body uses `delay_iterations:0,max_iterations:64|16`; SGLang uses `activities:["CUDA_PROFILER"],num_steps:64|16,with_stack:false,record_shapes:false,profile_by_stage:false`. SGLang `start_step` is deliberately omitted because it is an absolute counter.

The default threshold timeout is300seconds and generation deadline900seconds; control HTTP requests have a15second timeout. All are configurable positive bounds. A missing counter, decreasing counter, completed/failed stream, or threshold timeout prevents a new start. Early EOS is recorded rather than forced to continue. After any attempted start, a finally block sends `/stop_profile`, including when start times out and its effect is uncertain. An already-inactive response is recorded; other cleanup failures remain failures. If no start was attempted, no stop is sent to disturb an unrelated session. SIGTERM/SIGINT trigger cleanup.

A generation deadline may expire while the daemon generation thread is blocked in a socket read; this is explicitly reported and CLI exits nonzero after bounded cleanup. Process exit closes that client connection. The tool does not claim the server has immediately canceled the request; the primary should inspect health/guard state and use the existing owned lifecycle path if needed. Maximum controller time can exceed the generation deadline by bounded control calls. No profiler HTTP response proves a useful capture: verify the Nsight report, graph replay, workload phase and continuous guard telemetry separately.

Artifacts: `manifest.json` (input/controller/frozen Client hashes and any cap override), `selected-prepared-group.json`, normal `generation/{request.json,stream.jsonl,response.json}`, and `profile-control.json` with control request bodies, sanitized HTTP responses, timestamps, trigger counts, completion/error and cleanup status. The latter always marks `trace_only:true`, `speed_ranking_eligible:false`. The frozen Client's standard response includes its usual timing estimates; these instrumented values must never enter performance rankings.

Local tests run the real frozen Client through a mocked SSE transport to verify threshold ordering, exact engine bodies, no late trigger after EOS, missing/decreasing counters, failed-start cleanup, authentication and private URL checks:

```text
python -m unittest discover -s work/profile-tools -p test_profile_workload.py -v
```

No GPU or remote test has been performed by this implementation task. Profiling route protection still differs: vLLM's normal API-key middleware does not guard these routes, so private loopback remains mandatory; SGLang prefers its admin key when one is configured.
