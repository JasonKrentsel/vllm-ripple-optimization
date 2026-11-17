# Persistent026 source review

No source-level blocker was found in the reviewed026 configuration. This is a configuration/pin review, not final runtime qualification or a promotion decision. The live026 input archive and final benchmark results were not yet present locally at review time.

Compared with024, **only `run_id`, `hypothesis` and `max_runtime_seconds` change**. Serving command and environment values are identical. Explicit `max_runtime_seconds:null` removes runtime expiry through the reviewed guard while retaining the70,000,000,000-byte sampled memory fail-stop,1200-second startup timeout and owned subprocess-group termination. Omitted runtime still defaults to10800 seconds. The six entrypoint guard tests previously passed and were independently reproduced by the primary; they were not rerun here.

The deployment retains131072 context, two maximum sequences, batch1024, width15 with capture32, Red Hat mixed NVFP4/FP8 target, FP8 target KV, FP8 per-channel draft weights and native BF16 draft KV. Target and draft revisions are explicitly present in the hashed model lock. The local lock pins vLLM commit `2deea9af98f5d26334fa98cde44df2db4a09ba72` and wheel SHA `8e4e78e2a16b790ac7d7a966cc43184b46f1ddccd153c9c4815a9ecf10c4d73b`, Torch2.14.0+cu132, FlashInfer0.7.4, compressed-tensors0.20.1 and XGrammar0.2.9. The executable points to the previously rebuilt offline environment; actual026 loaded-package attestation remains part of the run archive.

Authentication uses the private mode0600 `secrets/api.key` file and the `VLLM_API_KEY` environment variable. The key is absent from command arguments and this report. Binding remains127.0.0.1. `VLLM_SERVER_DEV_MODE=1` is retained for local benchmark controls; document its retention and keep the current loopback/SSH access boundary at handoff. This is an observed configuration requirement, not an invented public exposure.

## Exact plugin byte caveat

The historical plugin staging manifest records `ripple_prefill_reasoning.py` SHA `de648a550ca17f099b2cd23845c5b37a70ddade11b0babfaa9eabbfc8d165ec7`,7149 bytes. The current Git checkout is LF-normalized: SHA `c7180bc8bdd21d9d26ccb50330a04869648d2ce76e67a023303222d4744b00ab`,6982 bytes. Converting exactly the local LF newlines to CRLF reproduces the historical expected hash. The **024 input TAR contains the original7149-byte plugin with the expected hash**. Two staged example configs have the same verified newline-only difference; other staged package files already match.

This is not a code-content change or a runtime parser defect. Restore historical deployed inputs from the exact hashed snapshot using the reviewed materializer. A plain Git copy must not be called byte-identical to the old manifest. Do not rewrite the frozen manifest or old TAR to conceal this difference. Verify026's runtime snapshot entry against its actual loaded plugin bytes when archived. `review.json` explicitly retains local manifest mismatches and the verified historical byte reconstruction.

The frozen plugin's comment and staging manifest still say experimental/unaccepted/runtime-unverified. Those are historical staging descriptions; link later runtime evidence as an addendum rather than altering frozen runtime bytes. Its explicit open-assistant-thinking opt-in, ordinary-request delegation and XGrammar combined reasoning/schema path remain the same code used by024. Final structured reasoning, tool, streaming and long-context behavior must be supported by026's own measured evidence.

## Final snapshot requirement

Before new benchmark traffic, freeze a **new complete named input snapshot** including the new matrix/controller packages, versioned While worker, all nested source-lock dependencies and actual unchanged serving config/model lock. Preserve the initial190-file snapshot. The existing collector closes the earlier matrix/held-out manifests; each newly introduced package must be explicitly covered as well. Exact source hashes, model revisions and review limits are in `review.json`.

Guard sampling is not a hardware allocation ceiling. No final capacity, quality, speed, held-out or72GB-card reliability claim is implied by this source review.

## Deployed026 addenda

The subsequently copied initial026 manifest matches the reviewed config, persistent guard, model lock, vLLM dependency lock and original7149-byte CRLF plugin. `026-DEPLOYED-MANIFEST.json` retains each check and the verified newline reconstruction where applicable. Its source commit is the expected `6d4d61e378dcb17314c54a4c0653d6c83d1077b8`.

The complete026 input TAR was then independently checked: SHA `9b33ccd0934e224441f2c1b1d82fcf5c07bc8295e037ee33154eeb8e46771f1a`, all190 listed file sizes and hashes, exact member set, and no duplicate/link/unlisted members. `026-TAR-VERIFIED.json` records this read-only verification. The earlier pending-archive statements remain historical review context; this initial snapshot identity is now verified. Later benchmark packages still require their own complete named snapshot before use.
