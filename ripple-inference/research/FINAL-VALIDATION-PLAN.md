# Final validation and remaining requirements

For the current agentic heldout execution, use [FINAL-HELDOUT-RUN-V001.md](FINAL-HELDOUT-RUN-V001.md). It keeps this plan's matrix003 headroom fixture and planned caps, pins its deployed bytes, and supersedes the older `bench-v3-r2` command below with the separately versioned `bench-v3-r3-while` harness. The remaining long-context and feasibility requirements still apply.

Freeze the chosen vLLM configuration before the first held-out request. Keep FP8 draft quantization as the user-selected default, retain 016 as the measured reference, and keep BF16/no-speculation controls archived. Neither a faster isolated stage nor lower memory alone qualifies a replacement. Every additional combination of draft width, backend, parser or scheduling settings needs its own final validation.

## Current evidence and remaining gates

| Requirement | Evidence for 016 | Final action / limitation |
|---|---|---|
| Exact Red Hat NVFP4 target | Pinned target/revision, mixed checkpoint layout and model lock retained | Bind the final server input manifest to the same target and tokenizer/template hashes; preserve dependency/image/source pins. Do not infer weight identity from a tokenizer hash. |
| FP8 target KV and FP8 draft default | 016 is the selected FP8-draft reference; target KV remains FP8 | Record actual target/draft dtype, scale source and dispatch from the final launch/log. A configuration flag alone is not runtime evidence. |
| Whole-device memory below 70,000,000,000 bytes | Final 016 guard peak 68,529,422,336 bytes | Keep the continuous conservative NVML guard active through startup, prefill, generation, tool loops and final tests. Report peak bytes and sample coverage. Sampling cannot prove that no shorter transient exists. |
| Two independent 131,072-token total windows | Separate strict dual-context capacity proof archived for 016 | Repeat on the exact final configuration. Require actual prompt/output usage, independent prefixes, positive output overlap correlated with at least two running requests, stable interruption counters and zero preemptions. Natural 114K-prompt matrix runs alone do not prove the near-full gate. |
| Active and useful speculative decoding | Active request counters; earlier matched speculation-off control demonstrates acceleration for its tested baseline | Preserve whole-request proposed/verified/accepted/round counts. New draft-width tuning needs same-pod matched control. If claiming a final-specific speculative speedup, run the same useful workload with speculation disabled on a separately frozen control. Never assign whole-request counts to reasoning phases. |
| Structured output, tools, streaming, multi-turn reasoning | Default ordinary-path JSON/tools and real tool loops passed; parser behavior is separately documented | Recheck the exact final stack and expose feature compromises. The optional 013 explicit-thinking/schema parser is separate: prefilled tool calling is unsupported. Do not claim every reasoning/schema/tool combination is interchangeable or silently change parsers in a speed comparison. |
| Correctness / quality | 016 tuning agentic suites finish 10/12; coding and reasoning 4/4, general 2/4 | Keep `general_field_projection` and `general_time_order` failures visible. They prevent full-suite/general ranking; category-qualified speed remains scoped. Final held-out results are still needed. Do not regrade strict answers, erase failures or claim broad quality from this small suite. |
| Long-context information use | Correct task-at-end long speed pairs and cold/warm replay | Execute the fresh distributed-record held-out pair below. Task-at-end background is not distributed retrieval evidence. Its quality pass cannot replace forced-capacity overlap proof. |
| Portable deployment | Exact pins and previously demonstrated offline-wheel cold rebuild retained | 96 GB success under a 70 GB sampled budget is not runtime or performance proof on the future 72 GB card. Revalidate actual target GPU memory, driver/CUDA compatibility, kernel availability, startup and capacity there. External model/wheel archives remain required. |

018 chunk 512 has correct observed stages and an under-limit guard peak, but no strict near-full capacity run and no clear speed advantage. Do not promote it or count it as fully qualified. Other pods must first establish their own matching control; compare within-pod ratios before combining evidence. Raw TPS across machines is not a controlled configuration comparison.

## Held-out inputs are prepared but not consumed

The primary reports actual-tokenizer preparation completed on pod A, with **126,940 and 126,926 prompt tokens**, six shared prefix tokens and 4,096 output tokens reserved: maxima **131,036 and 131,022**. The prepared directory is `/workspace/ripple-opt/prepared/heldout-long-quality-v001`; it is included in the 019 input manifest. This is owner-reported CPU preparation, not a serving or quality pass. Preserve its bytes and manifest, and bind them to the eventual chosen run before use.

The package has two deterministic independent archives, with answer records near the beginning, middle and end of complete rows. Its strict JSON oracle rejects extra prose, duplicate/extra/missing keys, noninteger values and incorrect checksum. The seeds and source lock are frozen. Local inspection of archived result paths found no held-out inference result; the primary owns verification that neither workload has been sent to a model before the final gate.

Run once in the frozen natural-output mode without `--schema`. An optional later schema variant is a repeated feature check, not another unseen held-out trial. A cap-exhausted or wrong result stays inconclusive/failed. If changing caps, prompts or server settings after seeing it, retain the original and label the new run as follow-up regression evidence.

The agentic held-out split contains 12 separate tasks: four general, four reasoning and four actual repository-tool loops. Use the unchanged `matrix-plan-003/agentic-tasks-headroom.json`, existing 8,192 maximum fallback and per-task caps, temperature zero and eight-turn bound. Do not replace small natural replies with padded synthetic throughput tasks.

## Bounded final sequence for the GPU owner

1. Freeze source/configuration/model/tokenizer/dependency hashes and hardware identity. Ensure only the assigned experiment owner uses that GPU, no profiling/archive transfer during timing, and the guarded process matches the selected run. Record any parser/backend exceptions.
2. Recheck JSON-schema output, actual tools, streaming reasoning/final handling and retained multi-turn history on the exact final stack. Validate active speculation where claimed. Keep the optional explicit-thinking/schema case separate from ordinary tools.
3. Run a fresh near-full dual-context capacity stress with the frozen harness, then its offline `capacity_evidence.py` audit. Retain forced-length capacity as capacity evidence only, never natural reasoning quality or speed.
4. Reset the idle owned server with the existing nonforcing helper, retaining complete pre/post metrics, reset result and process continuity. Execute the prepared natural held-out long pair. Capture full metrics/log after the pair. Positive cache labels alone are insufficient evidence.
5. Reset once before the whole held-out agentic suite, then run its unchanged split at C2. Capture after-suite metrics. Later tool-history prefixes may reuse cache; do not label each turn cold. Preserve every task, tool result, raw stream and final validator.
6. Recompute strict cumulative accounting and category coverage offline. A successful task can still have insufficient sustained interval/512-token coverage; retain it without awarding a qualified speed score. General/full-suite ranking requires their own quality and coverage gates, not success in other categories.
7. If a new final configuration is selected, repeat at least its decisive short and long speed controls on that same pod with matched cache conditions. Compare actual inputs, natural output identity/length, phase-specific rates and overlap. Cold and exact-prompt warm results remain separate. Report repetitions/variation when available; never turn one sub-1% run into a robust winner claim.
8. Stop new experiments at the saved goal deadline. Preserve failed/partial evidence, commit/push the branch, and let root review the merge and any recommendation change. If a mandatory final gate is missing, state it as missing rather than marking the technical objective achieved.

A bounded first final gate is four feature probes, two capacity requests, two long held-out requests, and twelve held-out agentic tasks. Actual tool turns are additional HTTP requests. Reserve roughly 15–25 minutes including cold prefill and evidence capture; this is scheduling allowance, not a runtime promise. A model that reaches caps can take longer, so respect the deadline and existing command timeouts.

## Existing command entry points

These are instructions for the owning GPU agent; this planning task executes none of them. Use the selected serving environment's Python, keep its API key inside `run_authenticated.py`, and use fresh output directories. The existing deployment stages repository `scripts/*.py` under `$ROOT/`; verify those deployed files against recorded hashes rather than copying over live inputs.

Execute and inspect one block at a time. Capture evidence on failure and stop dependent qualification rather than proceeding as if it passed. Confirm the actual configured loopback URL before substituting the example port. The development reset route is private-loopback administrative access, not an API-key-protected route.

```bash
ROOT=/workspace/ripple-opt
RUN_ID=REPLACE_WITH_FROZEN_FINAL_RUN
RUN_DIR="$ROOT/runs/$RUN_ID"
PY=REPLACE_WITH_SELECTED_VENV_PYTHON
TOKENIZER=/workspace/models/RedHatAI/Ripple-65B-Preview-NVFP4

# Separate near-full capacity proof, with reserved generation and its audit.
"$PY" "$ROOT/run_authenticated.py" "$PY" "$ROOT/reset_owned_prefix.py" \
  "$RUN_ID" --label final-capacity
"$PY" "$ROOT/run_authenticated.py" "$PY" -B "$ROOT/bench-v3-r2/ripple_bench.py" capacity \
  --engine vllm --base-url http://127.0.0.1:8000 --model ripple \
  --api-key-env VLLM_API_KEY --tokenizer "$TOKENIZER" \
  --context-tokens 131072 --max-tokens 2048 --concurrency 2 \
  --timeout 1800 --memory-limit-bytes 70000000000 \
  --label final-capacity-independent-c2 \
  --output "$RUN_DIR/final-capacity-c2-001"
"$PY" -B "$ROOT/bench-v3-r2/capacity_evidence.py" "$RUN_DIR/final-capacity-c2-001"
"$PY" "$ROOT/snapshot_evidence.py" "$RUN_ID" --label after-final-capacity

# CPU preparation is already complete; preserve the prepared directory.
# Run the natural held-out quality pair after the owner records a reset.
"$PY" "$ROOT/run_authenticated.py" "$PY" "$ROOT/reset_owned_prefix.py" \
  "$RUN_ID" --label final-heldout-long
"$PY" "$ROOT/run_authenticated.py" "$PY" -B \
  "$ROOT/heldout-long-quality-v001/heldout.py" run \
  --root "$ROOT" --tokenizer "$TOKENIZER" \
  --prepared "$ROOT/prepared/heldout-long-quality-v001" \
  --engine vllm --base-url http://127.0.0.1:8000 --model ripple \
  --api-key-env VLLM_API_KEY --server-manifest "$RUN_DIR/inputs-manifest.json" \
  --cache-label final-heldout-cold-pair \
  --cache-evidence "$RUN_DIR/prefix-reset-final-heldout-long/summary.json" \
  --output "$RUN_DIR/final-heldout-long-001"
"$PY" "$ROOT/snapshot_evidence.py" "$RUN_ID" --label after-final-heldout-long

# A separate reset precedes the entire agentic held-out suite.
"$PY" "$ROOT/run_authenticated.py" "$PY" "$ROOT/reset_owned_prefix.py" \
  "$RUN_ID" --label final-heldout-agentic
"$PY" "$ROOT/run_authenticated.py" "$PY" -B "$ROOT/bench-v3-r2/ripple_bench.py" bench \
  --engine vllm --base-url http://127.0.0.1:8000 --model ripple \
  --api-key-env VLLM_API_KEY --tokenizer "$TOKENIZER" \
  --tasks-file "$ROOT/matrix-plan-003/agentic-tasks-headroom.json" --split heldout \
  --concurrency 2 --repeats 1 --max-turns 8 --max-tokens 8192 \
  --temperature 0 --timeout 600 --memory-limit-bytes 70000000000 \
  --label final-heldout-agentic-c2-reset-before-suite \
  --output "$RUN_DIR/final-heldout-agentic-c2-001"
"$PY" "$ROOT/snapshot_evidence.py" "$RUN_ID" --label after-final-heldout-agentic
```

The held-out runner hashes the supplied cache evidence but does not independently certify it; the offline review must bind the full reset/snapshot files. The held-out long package's source-lock hashes and all frozen dependencies match in this analysis worktree. No serving request was made while preparing this plan.
