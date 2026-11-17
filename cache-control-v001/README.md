# Idle cache reset and one matrix stage

This standalone wrapper records full metrics before and after a confirmed local-cache reset, runs **one** allowlisted matrix stage, then records full metrics again. It never starts, stops, restarts, patches or reconfigures a server. No reset or GPU stage was executed while developing it. Fifteen mocked tests passed; the offline strict validator was also checked against archived005, retaining scheduling as eligible and assignment as capped/ineligible.

## Exact pinned API audit

**vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`:** `POST /reset_prefix_cache?reset_running_requests=false&reset_external=false` returns HTTP200 with JSON `{"success": true|false}`. HTTP200 alone is insufficient. The wrapper requires literal JSON boolean true; it never sends the option that preempts running requests. Held KV blocks can cause false even when a sampled activity gauge is stale. Successful reset clears cached block hashes; it does not unload model weights or reset the CUDA graph pool. The route exists only when development routes are enabled. [API response and parameters](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/serve/dev/cache/api_router.py#L20), [block-pool reset](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/block_pool.py#L861), [route registration](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/launchers/api_server/routers.py#L36).

The pinned vLLM API-key middleware guards only `/v1`, `/v2`, `/inference` and `/cohere`. **It does not authenticate `/reset_prefix_cache`.** Sending a Bearer header does not add server-side enforcement. The wrapper therefore permits only literal `127.0.0.1` or `::1` origins with explicit ports, disables environment proxies and refuses redirects. Its read-only missing-key401/valid-key200 checks establish authentication for `/v1/models`, not the reset route. Keep the backend on private loopback, without a public proxy to these administration routes. [Authentication middleware](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/serve/middleware/authenticate.py#L11).

For the primary agent's **new matched015/016 servers**, use the previously staged settings:

```text
environment: VLLM_SERVER_DEV_MODE=1
additional launch flags: --no-enable-scale-out --no-log-error-stack
existing private binding: --host 127.0.0.1
```

Both frontend defaults otherwise change from false to true with development mode. Boolean CLI generation explicitly supports `--no-...`; these flags preserve the original defaults. Development mode also adds developer/RL routes and includes configuration in the startup handshake. Scanning every Python source member in the archived wheel found no direct inference-kernel or per-token execution branch controlled by this environment variable. This is a source finding, not a measured proof of zero performance effect; record it identically for both comparison servers. Profiling routes are already registered in ordinary serving. Do not change running014. [Frontend defaults](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/common/cli_args.py#L210), [negative boolean flags](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/engine/arg_utils.py#L384), [startup handshake](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/engine/core.py#L2153), [ordinary/development route sets](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/serve/__init__.py).

**SGLang `0bcd822377da7b5718e674eaf9c870d349424dd1`:** `POST /flush_cache?timeout=0` returns HTTP200 with a body starting `Cache flushed.` only on success, otherwise HTTP400. The scheduler requires fully idle state, including running/waiting requests, chunked/overlap work and grammar queues. Its flush also clears request/token allocator pools, grammar cache, draft cache pools and device allocator cache. This is broader than vLLM's prefix-hash reset; cross-engine cold runs remain deployable-stack comparisons. The route uses `ADMIN_OPTIONAL`: if an admin key is configured it requires that key; otherwise the configured ordinary API key suffices. Use `--admin-key-env` for a separate SGLang admin credential. [HTTP route](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/http_server.py#L980), [idle/flush implementation](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler.py#L4730), [authentication rules](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/utils/auth.py#L127).

## What cache counters mean

- vLLM `prefix_cache_queries_total` and `prefix_cache_hits_total` count queried/cached **tokens**, cumulatively. The prefix reset marks local logging statistics for reset, but Prometheus counters continue through `.inc(...)`; they need not become zero. Subtract the settled post-reset snapshot from the post-stage snapshot for the group delta. Keep external-prefix counters separate: this wrapper requests only local reset and does not establish cold external storage. [Counter definitions](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/metrics/loggers.py#L667), [counter updates](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/metrics/loggers.py#L1173), [local reset flag](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/core/kv_cache_manager.py#L703).
- SGLang `prefill_effective_tokens_total` is a cumulative per-mode counter: `input`, `device_hit`, `host_hit`, `storage_hit`. Modes are pre-seeded at zero. `cached_tokens_total` updates on request completion and may be absent until a positive hit; newly appearing series have an unknown baseline in this wrapper, not an invented zero. `cache_hit_rate` is a per-report gauge, not a lifetime counter or proof of an empty cache. Scheduler reset clears its internal speculative/logging counts but does not zero these Prometheus token counters. [Effective-prefill counter](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/observability/metrics_collector.py#L898), [terminal cached-token accounting](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/observability/metrics_collector.py#L1761), [scheduler metric reset](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler_components/metrics_reporter.py#L571).

Raw labeled series remain separate, avoiding sums across duplicate rank/priority/source series. Report any nonzero hits **within** a c2 group; a cold start does not prohibit hits from a small shared prefix between the group's two requests. The primary agent must own traffic exclusively: sampled idle checks plus reset success cannot atomically prevent another client from submitting immediately afterwards. The wrapper records process-start continuity when exposed and marks it unavailable when absent. External/hierarchical persistent caches are outside this local-reset proof.

## Running one stage

Copy this package to `/workspace/ripple-opt/cache-control-v001`. The frozen matrix package and its real-tokenizer preparation must already be present at their existing default paths. Credentials remain in environment variables; their values are never recorded. Replace the run path with the actual pinned015 or016 directory:

```bash
python /workspace/ripple-opt/cache-control-v001/run_cold_stage.py \
  --engine vllm --stage general-short-c1 \
  --run-dir /workspace/ripple-opt/runs/ACTUAL_RUN_ID \
  --server-manifest /workspace/ripple-opt/runs/ACTUAL_RUN_ID/inputs-manifest.json
```

The wrapper verifies frozen source/package hashes, role-specific prepared-fixture hashes, the auditor revision and the three tokenizer/template hashes against the CPU audit. It explicitly passes the verified tokenizer path to the child, overriding ambient `TOKENIZER`. It checks inference-route authentication, requires two complete zero running/waiting samples, sends one nonforcing reset, records explicit reset success, verifies post-reset idle/counter stability, and invokes the existing `commands.sh` for that single stage. SGLang also requires a zero grammar queue. Required vLLM query/hit counter series and all four preseeded SGLang effective-prefill modes must be present. Missing/malformed activity or required counters, active requests, false reset success, unavailable routes and changed counter values/coverage stop execution. It never retries with force or launches another stage automatically.

Artifacts appear under `RUN_DIR/cache-control-matrix002-STAGE/`: full `.prom` snapshots, selected labeled values, reset response, authentication-check responses, stage log and summary. Responses/metrics are preserved exactly except that any reflected known credential value is replaced with `[REDACTED_CREDENTIAL]`; compact error output is also redacted. The original matrix artifacts remain under `RUN_DIR/matrix002-STAGE/`. Counter changes across the reset are treated conservatively as a continuity problem; investigate delayed metric publication or intervening traffic rather than treating historical values as zero. Fresh output directories are required.

For SGLang, change `--engine sglang`, provide the appropriate benchmark Python with `--python`, and optionally use `--admin-key-env SGLANG_ADMIN_API_KEY`. The helper does not enable either engine's metrics or administration routes. Its fixed cache label is `matrix002-local-cache-reset-per-group` on both engines; the saved reset semantics document their differences.

## Strict offline accounting gate

Run after each matrix stage, before ranking its speed:

```bash
python /workspace/ripple-opt/cache-control-v001/validate_matrix_streams.py \
  --stage-dir /workspace/ripple-opt/runs/ACTUAL_RUN_ID/matrix002-general-short-c1 \
  --strict-dir /workspace/ripple-opt/bench-v3-r2 \
  --output /workspace/ripple-opt/runs/ACTUAL_RUN_ID/strict-general-short-c1.json
```

This imports only the hash-pinned reviewed `bench-v3-r2/stream_speed.py` and its unchanged phase implementation. It rechecks final completion usage against the actual request cap and cumulative wire events, finite/monotonic timestamps, phase boundaries and recorded primary rates. Correctness, original window/memory/overlap qualification and all capped failures remain visible. It writes a new report and never alters the frozen benchmark. Any missing raw file or nonzero validation result blocks final speed qualification. Cache-reset confirmation alone is not a correctness or speed pass.

CPU tests: `python -B -m unittest discover -s cache-control-v001 -p 'test_*.py' -v`. All HTTP responses and stage execution in these tests are mocks. Source snapshots were read from the locally archived pinned vLLM wheel and existing pinned SGLang snapshots; their paths, hashes and original links are in `sources/manifest.json`.
