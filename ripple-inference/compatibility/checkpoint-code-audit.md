# Checkpoint custom-code audit

Audited the target's exact public files at revision `b23d6f294102d2266a77f166bd0a35574579810b`, without importing or executing them. The primary should compare the on-pod copies against these SHA256 values before reuse:

| File | SHA256 |
|---|---|
| configuration_ricursive.py | `002cb3915be9685eb962d617623bec14d45b5d6b5d46e689fac98a3b38cb6cf6` |
| modeling_ricursive.py | `edd55fd85f20864b7c2d43041d5a3efcad81e5f83c71b6c80b2fa03d8fe699ff` |

[configuration_ricursive.py](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/configuration_ricursive.py) is123lines. It only imports Transformers `PretrainedConfig`, defines architectural configuration fields, validates layer types, derives hybrid sliding-window metadata, and registers HF auto-map strings. No filesystem, shell, network, credential, or dynamic-code calls were found.

[modeling_ricursive.py](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/modeling_ricursive.py) is962lines. Imports are torch, Transformers, typing, os, and the local configuration module. Its environment read is limited to `RIPPLE_MLP_CHUNK` for bounded MLP activation allocation. The rest defines model layers, attention/cache behavior, and generation helpers. No shell/network/credential access or file writes were found. Static AST import/call evidence is saved in `checkpoint-code-audit.json`.

SGLang needs the custom `RicursiveConfig` because the checkpoint's `AutoConfig` mapping points to it. `--trust-remote-code` permits this config load. The registered native SGLang adapter should be selected for actual model execution; do not accept an unnoticed Transformers backend fallback to the HF model. Check the startup model class. The target tokenizer declares `TokenizersBackend`, with no tokenizer custom-code auto-map in its tokenizer config. The staged parser separately validates the tokenization against tokenizer.json.

The pinned DFlash2 repo lists no Python source files and its config uses model_type=qwen3 without auto_map. Thus it does not independently require downloaded Python code; the vendor plugin supplies the SGLang-specific NoPE integration.

Scope: this is source review of the pinned artifacts, not a security guarantee about package dependencies or a claim that unverified on-pod copies match. No checkpoint files were edited.

Launcher checks completed locally: `py_compile` passed for serve_redhat.py, model.py, and ripple_format.py using the real local Python. The wrapper's config-only `--print-args` path passed against the pinned local target/draft configs and all vendor hashes. An AST comparison found all36 emitted flags (including graph mode) declared by SGLang0.5.19 source, including the `--fp4-gemm-backend` CLI alias. `launch_server(..., run_scheduler_process_func=...)` matches the pinned HTTP server signature. Full imports and installed `prepare_server_args` validation remain the primary's environment smoke test.
