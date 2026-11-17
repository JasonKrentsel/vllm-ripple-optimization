# Separate draft attention window at the installed pin

**There is no exact configuration equivalent to SGLang's draft full-attention window limit in the inspected vLLM DFlash2 path.** vLLM can give draft layers sliding attention independently of the target, but the current resolver uses one common window for every sliding draft layer. It cannot preserve Ripple's four 4096-token sliding layers while bounding only its full-attention layer to 16384 through an existing dedicated option.

Scope: source-only review of vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`, archived Ripple DFlash2 config revision `35609b3be3dd08a822b3ba1257c1ea5dd6f87632`. No model, CUDA, remote process or engine was run.

The checkpoint specifies four `sliding_attention` layers followed by one `full_attention` layer, `sliding_window:4096`, `is_causal:false`, `no_rope_layers:[4]` and `max_position_embeddings:131072`. The full layer is also the NoPE layer.

| Draft config change | Resolved windows for layers 0–4 | Implication |
|---|---|---|
| None | 4096, 4096, 4096, 4096, full | Existing checkpoint semantics. |
| `sliding_window:16384` only | 16384, 16384, 16384, 16384, full | Extends the already-windowed layers; does not bound the full layer. |
| Additionally `dflash_config.use_swa:true` | 16384, 16384, 16384, 16384, full | The mixed `layer_types` list still selects the original full layer. The broad source comment about forcing every layer does not describe this mixed-list branch. |
| All five `layer_types` set to sliding, window16384 | 16384 for all five | Config-only bounded draft, but changes both the full layer and all four existing windows. |
| All five `layer_types` set to sliding, window4096 | 4096 for all five | Config-only alternative changing the previously full layer to a smaller window; different acceptance/quality hypothesis. |

These results were independently checked by executing only the isolated exact-source resolver with the archived JSON. `DFLASH-WINDOW-RESOLVER-CHECK.json` records the cases. This validates config resolution, not backend execution, memory allocation or output quality.

The existing implementation passes each resolved window into `Attention(per_layer_sliding_window=...)`, handles draft KV groups and per-group slot mappings, and retains absolute positions/max-model length separately. Therefore an all-SWA draft configuration is source-supported without lowering the 131072 position limit or introducing a draft-length cutoff. It remains unverified on this precise FP8 draft/SM120 tuple. Window size is an attention rule, not a declaration that the model cannot speculate beyond that absolute position. `disable_sliding_window` must remain false; the generic model-length validation can clamp length when sliding attention is disabled.

Do not use target `--hf-overrides` JSON as a presumed draft-only control: `compose_draft_hf_overrides` forwards only selected RoPE keys from dict overrides. A future config-only trial would need a separately frozen draft config/model directory referencing unchanged hashed weight bytes. Keep the original config intact. Preserving four4096 windows plus one16384 window would require changing the per-layer resolver/attention setup; that is outside this no-port source task.

Recommendation after the independent chunk512 test: do not claim an existing exact16384 full-layer knob. If the primary chooses to test a bounded draft without a code change, treat all-SWA4096 or all-SWA16384 as a distinct model-config experiment. Keep target131072, FP8 target KV, speculation width, quantization and sampler fixed; verify actual resolved layers, long-position speculative counters, correct long-context tasks, full serving capture and two-request memory. Measure output TPS and acceptance together. A windowed draft still projects context states during target prefill, so it should not be presumed to remove all long-prefill work.

Exact source anchors under `vllm/`:

- `model_executor/models/qwen3_dflash.py:91`: explicit causality precedence; `:136–186`: layer/window resolution; `:264–278`: per-layer attention constructor; `:797–827`: context projection and cache insertion.
- `model_executor/models/ricursive_dflash2.py:38`: NoPE restore remains independent of sliding/full selection.
- `v1/worker/gpu/spec_decode/dflash/utils.py:16–50`: separate draft model config and attention setup.
- `v1/worker/gpu/spec_decode/dflash/speculator.py:340–367`: draft KV grouping; `:525–529`: full absolute sequence-position handling.
- `config/speculative.py:1376–1467`: target dict override filtering; `config/model.py:2683–2706`: model-length handling and the sliding-disabled clamp.

## Final projection freeze check

The package's new prepared config and README updates do not change the previously reviewed runtime patch. Every entry in `FROZEN.json` matches its recorded byte size and SHA256. All nine regular files in `deployment.tar` match `runtime-manifest.json` and the local runtime files. The patch remains `ef292cfb65949ab7a5aa68dfbf46a0787b6f32fcd1fcb7c5a568095b72083685`; deployment tar remains `210df9bd276d5928b47230b89c5d56428bfb960b891a468426f880d776117180`.

The prepared projection config matches candidate016's complete serving argument list and 70e9 ceiling. Its only changed top-level fields are command prefix, run ID, hypothesis and environment; the only changed environment keys are `VLLM_CACHE_ROOT` and `TORCHINDUCTOR_CACHE_DIR`. The baseline hash matches `CONFIG-DIFF.json`. Independent machine-readable evidence is `PROJECTION-FINAL-FREEZE-CHECK.json`. This reconfirms source-review clearance only; GPU gates are still required.
