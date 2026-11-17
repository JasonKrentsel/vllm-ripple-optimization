# Offline meaningful-context comparison plan

This reader prepares same-pod comparisons of A026→A027 and B005→B006. It makes no GPU or network calls. No paired ranking from these in-progress matrices is asserted by this package. Nine CPU tests include a real archived016 stream/comparator integration, synthetic counter/PID failure checks, and explicit cross-pod refusal.

Independent review cleared reader SHA256 `8d17b294cd3f5292e4deea454e8d5f26b50a1e6155c5aa008bbc83cbcccba624`, reproduced all nine tests, and separately checked that failed outer gates erase provisional qualified ratios. This clearance validates the offline reader; completed A/B archive comparisons remain separate work.

Run after the owners archive complete source/input/control/raw-stream evidence. Supply each run's exact CPU-prepared directory and the reviewed release002 source lock. Prepared copies may be identical, but their audits must match their respective controller bindings. The original input manifests and supplemental source manifests remain separate. A uses `inputs-manifest.context001.json`; B uses `context-inputs-manifest.json`; the reader resolves only the names explicitly bound by each saved controller.

```powershell
.venv/Scripts/python.exe -B ripple-inference/research/context-comparison-v001/compare_context.py `
  --pair a026-a027 --a ABSOLUTE_ARCHIVE_A026 --b ABSOLUTE_ARCHIVE_A027 `
  --prepared-a EXACT_PREPARED_COPY_FOR_A026 --prepared-b EXACT_PREPARED_COPY_FOR_A027 `
  --source-lock ripple-inference/context-matrix-v001/source-lock.json `
  --cache-helper ORIGINAL_REVIEWED_CACHE_HELPER_DAE4399_BYTES `
  --model-manifest EXACT_COMMON_MODELS_LOCK_JSON `
  --output FRESH_ANALYSIS_DIRECTORY
```

For B use `--pair b005-b006` and the B005/B006 archives. Different run pair names or recorded GPU UUIDs refuse comparison. Configuration differences are retained in the bound config objects. The frozen model-metadata proof verifies both server-manifest hashes, a common `models.lock.json` hash, the exact Red Hat checkpoint revision and tokenizer identities; it does not reread weight shards or query a live GPU.

The reader reuses these exact existing components:

- `speed-compare-v002`: input equality, per-lane output rates, natural token lengths, full/first512 reasoning windows, whole-request speculative counters, union-of-output-interval aggregation.
- `matrix-report-v001`: archived strict-report hash/coverage binding and malformed-evidence handling.
- `bench-v3-r2/stream_speed.py`: bounded cumulative counts, timestamp monotonicity, final-usage reconciliation, unchanged reasoning-boundary algorithm.
- `bench-v2/telemetry.py`: recomputation of the entire stage telemetry summary, NVML total-minus-free coverage and preemption counter evidence.
- Existing `overlap_analysis.py`: both-output-span and reasoning-span overlap, finite-pair imbalance, and observed cumulative-token endpoints strictly inside common overlap without interpolation.
- Reviewed cache helper: metric parsing, idle evidence, successful reset response and nonnegative counter-continuity checks.

General and coding primary TPS includes generated reasoning and final output after the first cumulative token burst. Phase-isolated reasoning TPS remains a secondary view with its own coverage. TTFT, output counts, truncation, saved semantic checks, exact request/answer hashes and whole-request draft statistics remain available in JSON. The reader does not rerun model-generated code or claim request-wide acceptance is reasoning-only acceptance.

Qualification requires exact prepared/actual request controls, same-pod proof, bound source/model/tokenizer identities, successful cold reset, stable recorded PIDs and counters, complete raw stream/usage evidence, all task checks passing, natural completion, sufficient measured output, C2 output overlap and under-limit memory. A post-stage process snapshot provides start ticks once; the proof is recorded PID continuity, not two independent start-time samples. Memory is a hard constraint and never adds a performance score. A matched failed or missing group stays visible with no qualified ratio. Original frozen comparator ratios are cleared when an outer evidence gate fails.

All 16 original groups remain in the inventory. Natural output length and content may differ across configurations; full-block/aggregate changes can include finite-pair tails. Context buckets contain different deterministic facts, so they support within-bucket configuration comparisons rather than pure same-task context scaling. No raw cross-pod ranking or universal winner is produced.

The B005 checkpoint exercised the real supplemental-manifest and control formats: the reader reproduced eight eligible original groups, six cap-containing groups and two functional-failure groups. This is a single-run format/evidence check, not a paired ranking or final guard observation. The captured server remained ready; later headroom work can change the eventual whole-run peak. The provisional report is retained under `checkpoint005-format-check` with these limits.

B005 uses the earlier reset driver `1b09084d...`, whose ownership check verifies absolute guard/config argument membership and ready state. A's newer `87de55c0...` additionally checks exact argument shape, resolved paths and live/recorded config equality. Both exact source revisions retain identical idle/reset/counter logic. The reader records which proof was used and requires every saved driver hash to match its bound manifest; it does not silently treat legacy ownership evidence as the stronger later proof. Missing snapshot, source, PID or counter evidence still rejects qualification.

## Larger-cap diagnostic

The initial 4K coding lane-zero cap is a truncation observation, not proof of a wrong implementation or an engine incompatibility. A narrow matched diagnostic can increase only the outer output cap for the same prepared messages, fixture seed, task metadata and sampling settings. Preserve the original 4,096-cap result and label the new cap condition separately. A 16,384 reserve fits the 4K input comfortably; every selected larger-context request must still satisfy actual prompt count plus reserve ≤131,072.

Do not expand a headroom matrix solely from this one case: coding at32K already completed in the reported partial run. If owners authorize a broader diagnostic after both control matrices finish, freeze the union of failed/capped group IDs before reruns, use identical changed caps across compared configurations, and retain successes/failures from both cap conditions. The separately assigned headroom builder is responsible for exact outer-cap-only delta validation. This original-matrix reader intentionally pins16 groups and cap4,096; it must not silently absorb diagnostic results.
