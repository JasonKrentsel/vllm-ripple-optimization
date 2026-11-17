# Final held-out long-context quality pair

Prepared for the eventual chosen configuration. **No serving request has been run by this package's author.** CPU tests use a character tokenizer; primary must prepare with the actual local tokenizer before execution.

Two frozen checksum archives use new seeds `26473919` and `48270583`. Each archive contains three integer answer records at approximately 5%, 50%, and 95% of its complete data rows. The final answer must be exactly one JSON object with `early`, `middle`, `late`, and `checksum`, where `checksum = 3*early + 2*middle + late`. The expected answer is stored only in the local fixture oracle; prompt instructions and optional schema contain no answer constants. The archive itself supplies the required values.

The existing, source-pinned `long-quality-v2/quality_fixtures.py` builds complete record boundaries. Preparation fits each prompt to **126,944 tokens or at most 256 fewer**, reserves **4,096 output tokens**, and keeps total context below **131,072**. Prefix overlap must be below 256 tokens. A frozen `bench-v3-r2` Client records raw SSE, request/response, usage, and whole-request speculative counters. Its Telemetry records server metrics and GPU observations. The package does not replace those components.

## Commands for the primary agent

Stage this directory under `/workspace/ripple-opt/heldout-long-quality-v001`; keep the pinned `bench-v3-r2` and `long-quality-v2` under the same root. The `source-lock.json` hashes must match before preparation or execution. Use the chosen environment's Python. Examples use the verified restored vLLM environment:

```bash
PY=/workspace/ripple-opt/venvs/vllm-offline-check-001/bin/python
ROOT=/workspace/ripple-opt
PKG=$ROOT/heldout-long-quality-v001
TOKENIZER=/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4

# CPU tokenizer preparation only; no endpoint or CUDA execution.
"$PY" -B "$PKG/heldout.py" prepare \
  --root "$ROOT" --tokenizer "$TOKENIZER" \
  --output "$ROOT/prepared/heldout-long-quality-v001"

# Run only after final configuration selection, with its guard active,
# exclusive traffic, and separately recorded prefix-cache state.
"$PY" -B "$PKG/heldout.py" run \
  --root "$ROOT" --tokenizer "$TOKENIZER" \
  --prepared "$ROOT/prepared/heldout-long-quality-v001" \
  --engine vllm --base-url http://127.0.0.1:8000 --model ripple \
  --api-key-env VLLM_API_KEY \
  --server-manifest /ABSOLUTE/PATH/TO/FINAL/inputs-manifest.json \
  --cache-label final-heldout-cold-pair \
  --cache-evidence /ABSOLUTE/PATH/TO/CACHE-RESET-EVIDENCE.json \
  --output /ABSOLUTE/FRESH/RESULT/DIRECTORY
```

The key must already be supplied through the named environment variable, for example through the existing authenticated wrapper. Literal loopback HTTP only; proxies and redirects are disabled. The runner requires two idle server samples, then submits the two requests through a barrier. It never resets caches or changes server state beyond these inference requests. It records the supplied cache evidence's hash; it does not independently certify that evidence.

Add `--schema` only for a separate optional schema feature run, and use a fresh output directory. The schema contains types and field names, not oracle values. Reusing these fixtures after the first inference is a regression/feature repetition, not another unseen held-out trial. Run one frozen mode first as the held-out gate; do not tune against the answers and relabel subsequent attempts as held-out.

## Qualification

- Natural `stop`, stream terminator, correct whole-answer JSON and exact actual token usage are required. Duplicate keys, prose/fences, extra/missing keys, floats/bools instead of integers, and wrong checksum fail. `length` is inconclusive even if a partial answer looks correct.
- Active per-request speculation must be established for both responses. Its counters describe the whole request, not a reasoning phase or speed benefit.
- Complete NVML sampling and sampled peak `max(used,total−free) < 70,000,000,000` are required. The primary's continuous guard remains necessary; sampling is not an allocator hard cap.
- Available interruption counters must be finite, nonnegative, integer-valued, monotonic, have unchanged series coverage, and yield zero increase. Missing counters are explicitly unverified. SGLang with absent retraction counters can produce `conditional_pass_missing_retraction_counter`, with `pass:false` and exit code2. Resets, disappearing series, or positive increments never pass. A vLLM missing counter is also not qualified.
- Two requests are submitted concurrently; output-interval overlap and running samples are reported. Short natural responses may lack observed overlap. No minimum length, repeated text, or artificial output padding is used to manufacture concurrency. This feature-quality pass does not replace the separate strict dual-context capacity proof.

No new TPS ranking is produced. Legacy metrics remain in the preserved Client responses, but are not used for qualification or a speed claim. Result directories and preparation directories must be fresh. Source and tokenizer hashes, server-manifest hash, prepared fixture hash, cache label, and optional cache-evidence hash are recorded. Any anomalous exact API-key reflection in saved JSON/SSE is redacted and explicitly listed in `credential-redactions.json`.

Seven CPU tests cover fixture positions/independence/window, oracle negatives, cap exhaustion, invalid counts, interruption-counter failures, and absent overlap. Tests do not establish real-tokenizer preparation, model correctness, GPU fit, or live counter availability.
