# Runtime package003: frozen parser002, new feature probe

The plugin in this directory is **byte-identical to parser v002**, SHA256 `de648a550ca17f099b2cd23845c5b37a70ddade11b0babfaa9eabbfc8d165ec7`. No parser behavior changed. The archived `environment/parser-cpu-report-002.json` passed all ten native CPU checks, including ordinary reasoning/tool parity, streaming/nonstream parsing, and cross-token schema boundaries. Runtime serving remains unverified until the primary agent runs this package. The original v002 directory is untouched.

`probe_runtime.py` is a bounded feature client that uses the frozen repository `bench-v2` transport/telemetry, `reasoning-cases-v2` independent exact oracles, and optional `long-quality-v2` fixtures. It never launches/stops a server. Credentials come from the named environment variable, never argv values or saved requests. It accepts only loopback HTTP endpoints, refuses a nonempty output directory, hashes its input sources/tokenizer, saves exact prepared payloads, and requires the plugin hash above. `--prepare-only` loads the local tokenizer and prepares files without endpoint/GPU calls.

## Launch isolation

The proposed `candidate-vllm-prefill-runtime-003.json` derives from baseline005. Its only serving changes are the reasoning-parser name, plugin path, and explicit XGrammar selection:

```text
--reasoning-parser ripple_prefill_experimental
--reasoning-parser-plugin /workspace/ripple-opt/plugins/ripple-prefill-v003/ripple_prefill_reasoning.py
--structured-outputs-config '{"backend":"xgrammar"}'
```

It retains DFlash width7, BF16 draft KV, FP8 target KV, context131072, two sequences, baseline graph sizes and memory settings. Run it only after the current server is stopped, under the existing authenticated whole-device70,000,000,000-byte supervisor. The primary agent may later apply the same parser to a proven speed candidate as a separate combined experiment; this proposal does not silently combine it with B12x or width15.

```sh
/workspace/ripple-opt/venvs/vllm-cu132-2deea9af9/bin/python \
  /workspace/ripple-opt/scripts/serve_guarded.py \
  /workspace/ripple-opt/configs/candidate-vllm-prefill-runtime-003.json
```

Assume this directory has been copied to `/workspace/ripple-opt/plugins/ripple-prefill-v003/`, the frozen benchmark repository files remain under `/workspace/ripple-opt/`, and the supervisor/API client has the private `VLLM_API_KEY` environment variable already populated. Do not print or place its value in a command. The config/input snapshot must be frozen before the run.

## Three gates, stop after a regression

1. **Quick:** rerun the exact ordinary baseline smoke requests first: plain streaming, nested JSON, adversarial JSON, and an executed arithmetic tool round trip. Their request shapes have no assistant prefill, so the plugin should take its native path. Require the same four behavioral passes; also require per-request verification for the two structured cases and first tool turn. Then force the assistant continuation `<think>\n` on `317*23 -89*7`, with a schema that only requires an integer `answer`. The oracle-only answer6668 is not embedded in the schema. Require streamed reasoning, exact final JSON, normal completion, correctly counted prompt/window, and positive actual verification counts.

```sh
/workspace/ripple-opt/venvs/vllm-cu132-2deea9af9/bin/python \
  /workspace/ripple-opt/plugins/ripple-prefill-v003/probe_runtime.py \
  --repo-root /workspace/ripple-opt --stage quick \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --api-key-env VLLM_API_KEY --timeout 600 \
  --output /workspace/ripple-opt/results/PARSER_RUN_ID/parser-quick-001
```

2. **Natural reasoning:** use the unchanged six-job scheduling fixture, which has previously produced thousands of reasoning tokens and has an independently checked optimum plus a feasibility/witness validator. Run the exact same user prompt and assistant prefill first without grammar, then with its JSON schema. Both use temperature0/seed42, output cap16384, and identical prompt history. The schema contains types, keys and nonnegative ranges, not the answer. This is a quality/control comparison, not a speed comparison: the second request can reuse the prefix and the grammar intentionally changes permitted outputs.

```sh
/workspace/ripple-opt/venvs/vllm-cu132-2deea9af9/bin/python \
  /workspace/ripple-opt/plugins/ripple-prefill-v003/probe_runtime.py \
  --repo-root /workspace/ripple-opt --stage natural \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --api-key-env VLLM_API_KEY --timeout 600 --min-reasoning-tokens 512 \
  --output /workspace/ripple-opt/results/PARSER_RUN_ID/parser-natural-001
```

Require both complete exact answers, at least512 retokenized reasoning tokens, streamed reasoning, and positive accepted drafts plus actual verification. A correct shorter rationale can pass `feature_pass` but leaves this requested long-reasoning trial **inconclusive**, not evidence that the parser is broken. Do not force padding, minimum generation length, or repetitions to reach the threshold. If the schedule naturally ends short, a separate unchanged assignment fixture is available with `--task-id reasoning_v2_assignment_6x6`. An output-cap finish is inconclusive; a wrong completed answer is a model/quality failure and does not by itself prove a formatting failure. This uses existing tasks; it is not held-out validation.

3. **Long context:** after the first two gates pass, test the existing whole-row checksum fixture near the128K window. By default, the probe deterministically rebuilds the `tuning_checksum` fixture using `long-quality-v2/quality_fixtures.py`, context131072, output reserve8192 and margin128. It preserves every record and checks the extra assistant continuation fits. Optionally pass `--fixture-file /path/to/original/fixtures.json` to reuse a frozen fixture; no truncation, record edits, answer constraints or oracle changes occur. The final-answer schema remains four integer fields, while exact retrieved values/checksum remain evaluator-only.

```sh
/workspace/ripple-opt/venvs/vllm-cu132-2deea9af9/bin/python \
  /workspace/ripple-opt/plugins/ripple-prefill-v003/probe_runtime.py \
  --repo-root /workspace/ripple-opt --stage long \
  --tokenizer /workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4 \
  --api-key-env VLLM_API_KEY --timeout 600 \
  --output /workspace/ripple-opt/results/PARSER_RUN_ID/parser-long-001
```

This again compares identical prefilled user prompts unconstrained/constrained. Long **context** is distinct from long **reasoning**: checksum arithmetic can correctly finish after a brief rationale, so this stage requires nonempty streamed reasoning rather than512 tokens. Use `--schema-only` if the matched unconstrained control already exists with these exact prepared payloads; do not equate a different earlier prompt with that control. Final structured content must parse as one whole JSON object with no fences, prose, duplicate keys, nonfinite numbers, extra keys, or wrong types, and satisfy the independent oracle. The natural fixture validators also check the exact fixture schema through their required key/type/range/witness rules.

The default per-request timeout is600 seconds; the long/natural stages each issue at most two requests. Quick issues the five ordinary smoke turns plus one arithmetic request. Memory enforcement belongs to the existing supervisor; telemetry is supplementary. A parser gate pass does not re-prove two concurrent128K capacity. Re-run the required capacity/feature gates on any final combined candidate.

## Speculation evidence and its limits

The probe retains raw per-request counters and SSE. For vLLM it requires positive rounds, proposals and verified drafts, with proposed >= verified >= accepted. The longer reasoning gate also requires accepted >0. These show real speculation remained active for the request; they do **not** show which accepted tokens belonged to reasoning versus final JSON, nor establish acceleration. A separate matched spec-off process is needed for that speed claim. The inherited bench-v2 `generation_span_normalized_tps` uses a burst-imprecise formula and must not be used to rank this feature trial; use the current speed harness later with matched conditions.

Archived baseline005 already establishes that ordinary schema output does not globally disable DFlash:

| Case | Completion tokens | Reasoning tokens | Verify rounds | Proposed / verified | Accepted |
|---|---:|---:|---:|---:|---:|
| Plain READY |2|0|1|7 /7|0|
| Nested schema |29|0|4|28 /28|25|
| Adversarial schema |29|0|10|70 /70|19|
| Tool request |55|18|10|70 /70|45|
| Tool followup |2|0|1|7 /7|0|

Every ordinary smoke passed. Short two-token replies have real verification but zero accepted drafts; this is not evidence of global fallback. Counts and each archived response hash are in `baseline005-speculation.json`. Acceptance ratios for nested/adversarial schema are25/28 and19/70 respectively, whole-request only. No phase or speed claims follow.

## What native SGLang currently does better

The pinned author-supported SGLang integration already passed explicit-prefill reasoning plus JSON through its native reasoning/structured-output path. SG002 arithmetic returned the correct answer with90 completion tokens, nonempty reasoning,19 verification rounds and71 accepted drafts. SG003 also passed the near-limit structured checksum with113 completion tokens,17 rounds and95 accepted drafts. Thus it requires no extra experimental combined XGrammar/parser plugin to expose this particular capability.

This vLLM fallback is narrower: only an explicit final assistant continuation with an unclosed `<think>` opts in; only JSON-schema constraints are composed; explicit prefilled tools are deliberately rejected. Ordinary native tool mode remains supported and must pass the regression probe. Do not claim SGLang has passed explicit-prefilled tools merely from ordinary tool tests. Native SGLang defers the final JSON grammar around reasoning; this plugin instead constrains a combined sequence that excludes `</think>` and `<tool_call>` from its free-text segment until the delimiter. The two output policies are not identical distributions. Neither this feature advantage nor the source audit is an engine speed ranking.

Local validation: seven CPU unit tests and Python syntax compilation passed. They cover the frozen plugin hash, identical control prompts, no answer encoded in schema, strict JSON negatives, correct/incorrect oracle outputs, short/missing reasoning, absent/invalid speculative evidence, caps and prompt-count mismatches. They do not initialize a model, import the serving plugin into the local Windows environment, or prove runtime compatibility. No remote/GPU calls were made by this subagent.
