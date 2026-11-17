# Cache controller v002 for matrix003

This is a separate version of the independently reviewed v001 controller. The reset, authentication, idle checks, required counter coverage, credential redaction, source/tokenizer/auditor verification and failure behavior are unchanged. Differences are limited to plan003/prepared003 paths, four prepared-file roles, matrix003 output paths, and the added `reasoning-short-c1` stage. The cache-policy label deliberately remains `matrix002-local-cache-reset-per-group` because the policy has not changed. All v001 files remain untouched.

Sixteen mocked tests pass, including the new single-stream scheduling control. No endpoint, reset or GPU call was made during development. The offline strict stream validator is byte-identical to v001 (`e818b511d3b7765f5561abe1c0655ec04c59044a963f5390f805e99c9e349bc3`). Its behavior and pinned analyzer hashes are unchanged.

```bash
python /workspace/ripple-opt/cache-control-v002/run_cold_stage.py \
  --engine vllm --stage reasoning-short-c1 \
  --run-dir /workspace/ripple-opt/runs/ACTUAL_RUN_ID \
  --server-manifest /workspace/ripple-opt/runs/ACTUAL_RUN_ID/inputs-manifest.json

python /workspace/ripple-opt/cache-control-v002/validate_matrix_streams.py \
  --stage-dir /workspace/ripple-opt/runs/ACTUAL_RUN_ID/matrix003-reasoning-short-c1 \
  --strict-dir /workspace/ripple-opt/bench-v3-r2 \
  --output /workspace/ripple-opt/runs/ACTUAL_RUN_ID/strict-matrix003-reasoning-short-c1.json
```

The controller's only allowed network destination remains a literal loopback origin. vLLM's cache-reset route is **not** protected by its API-key middleware; retain the private binding and no public proxy. Development-mode launch flags remain `--no-enable-scale-out --no-log-error-stack` on both matched servers. A missing route or false reset result stops the stage without any restart or forced reset. SGLang flush semantics remain broader than vLLM's prefix-hash reset. Refer to the immutable v001 README/source snapshots for the exact pinned API audit and interpretation of cumulative cache counters.

CPU check: `python -B -m unittest discover -s cache-control-v002 -p 'test_*.py' -v`. Package hashes, parent-controller provenance and the complete intended-change list are in `package-manifest.json`. Real tokenizer preparation and Linux shell validation belong to the primary agent before execution.
