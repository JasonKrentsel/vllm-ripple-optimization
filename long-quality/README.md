# Separate long-context final-answer quality probe

Prepared November 16, 2026. Code is in `work/long-quality/`; it imports the existing client, telemetry, tokenizer loader, and repaired token-count helper from sibling `work/bench/`. It does not change the frozen capacity prompts or their results. No GPU requests were made while building this probe.

The earlier capacity stress used forced 2048-token output, sometimes entirely consumed by reasoning. Correct values found only inside a truncated reasoning stream are not a usable final answer, but that truncation also does not establish a retrieval failure. This separate test gives the model a larger natural-completion reserve and removes unrelated output instructions.

## Fixtures

Four fixed independent archives form a tuning pair and a held-out pair. Each pair contains:

- Retrieval of three 16-letter values from records near 5%, 50%, and 95% of the archive.
- Retrieval of three integers at the same positions and a small cross-record calculation: `checksum = 3*early + 2*middle + late`.

Every answer marker occupies a complete standalone line. All distractor records are also complete lines. Whole-row token fitting avoids inserting markers in the middle of a record or a partially decoded token. Instructions ask for a concise JSON final answer, with no record-format essay. The checksum task is a simple retrieval-plus-arithmetic check, not a broad long-context reasoning benchmark.

Defaults: 131072 total context, 8192 output reserve, 128 extra margin, prompt target 122752 tokens. Actual local prompt size must be within 256 tokens of that target. Server prompt/output usage is checked again after inference. The 8192 cap includes reasoning and final output; it is not an additional reasoning allowance on top of 8192 final tokens.

All requests and local template counts explicitly use `chat_template_kwargs.clear_thinking=false`. Optional `--structured` supplies a strict final-answer JSON schema with types, required keys, and no additional properties. It includes **no expected values, enums, or answer constants**. Structured and unconstrained results are separate configurations and should not be pooled.

## CPU preparation and bounded execution

Only the primary schedules endpoint/GPU work. Example paths below assume `long-quality/` and `bench/` were uploaded alongside each other in `/workspace/ripple-opt/`.

```bash
python /workspace/ripple-opt/long-quality/probe.py prepare \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --split all --output /workspace/ripple-opt/quality-fixtures-001
```

`prepare` loads existing local tokenizer files only, creates complete payloads, verifies template lengths, records marker positions and expected answers, and writes hashes. It does not contact an endpoint. Preparing the held-out pair does not consume it for configuration selection; running it and using its performance to guide tuning does.

```bash
python /workspace/ripple-opt/long-quality/probe.py run \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --fixtures /workspace/ripple-opt/quality-fixtures-001/fixtures.json \
  --split tuning --concurrency 2 --structured \
  --base-url http://127.0.0.1:8000 --model ripple \
  --api-key-env VLLM_API_KEY --timeout 1800 \
  --label candidate-structured-long-quality \
  --output /workspace/ripple-opt/runs/NEW-QUALITY-RUN
```

Use a fresh directory for each preparation/run. `run` uses the budgets saved in the prepared fixtures and recounts every prompt with the current local tokenizer; it rejects template/count mismatches. Changing run-time `--max-tokens` does not override prepared fixtures. Regenerate a new fixture set to change the reserve, and preserve both sets.

Run `--split heldout` only for finalists. For a matched speculation-disabled comparison, use the exact same prepared fixtures and add `--observe-speculation`; this removes the requirement for positive speculative steps/proposals without inventing absent metrics. Without that flag, a correct response lacking evidence of active speculation is inconclusive. Positive acceptance and speed improvement are reported separately; activity alone is not acceleration.

## Classification and evidence

- **Pass:** complete `stop` response, exact final JSON keys/values/types, valid actual token window, and active speculative counters when required.
- **Fail:** complete final answer that is wrong or violates the requested JSON format.
- **Inconclusive:** output stops because of length, actual usage is absent, or required speculation activity is unverified. Even a correct-looking partial final answer remains inconclusive when the server reports `length`.
- **Error/invalid:** transport/server errors, unexpected finish reasons, or prompt/output usage outside the intended window.

The checker rejects duplicate JSON keys, extra fields, Boolean values substituted for integers, Markdown fences, and answers found only inside reasoning. It preserves server usage, reasoning tokens when reported, proposed/verified/accepted speculative counters, request/response/SSE artifacts, tokenizer and harness hashes, and GPU/server telemetry. Marker token offsets are explicitly user-text prefix counts excluding chat-template overhead.

The overall run also requires available sampled whole-device memory within 70,000,000,000 bytes. The existing primary-owned memory guard must remain active: this script samples memory and can stop before another pair, but it is not a hard GPU allocation limit or an immediate kill watcher.

Pairs launch at a barrier, but this quality probe does not declare simultaneous KV residency merely from concurrent submission. Keep the separate passed capacity evidence. It likewise does not establish broad accuracy or performance on the future 72 GB GPU.

Local verification: six CPU-only tests pass, covering Mapping-shaped tokenizer output, complete line boundaries, token fitting, deterministic independent seeds, answer-free schemas, checksum oracles, exact final-answer validation, truncation classification, and missing usage/speculation handling. The actual model/tokenizer preflight and GPU quality results remain for the primary to run.
