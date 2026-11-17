# Per-request cache evidence on the current vLLM launch

At exact vLLM source commit `2deea9af98f5d26334fa98cde44df2db4a09ba72`, `vllm/entrypoints/common/cli_args.py:156` defaults `enable_prompt_tokens_details` to false. `vllm/entrypoints/openai/chat_completion/serving.py:98` (`_make_prompt_tokens_details`) immediately returns `None` unless enabled. The streaming final-usage path calls that helper at approximately line891.

The saved baseline015 configuration does not enable `--enable-prompt-tokens-details`. Therefore even with `stream_options.include_usage` and continuous usage, its raw final usage may not contain per-request `prompt_tokens_details.cached_tokens`. Missing is not zero.

A positive, continuous Prometheus prefix-hit delta during an otherwise exclusive warm pair establishes group-level reuse. It does not by itself establish that **both** independent long prefixes were retained or how much of each prompt was cached. Preserve the per-lane evidence as unavailable and do not infer it from lower TTFT or from the group sum.

For a future separately frozen launch, the supported reporting flag can expose per-request cache usage. It changes observable response metadata, so record it in the input epoch and compare effective workloads explicitly. This note does not request a restart or alteration of current015. The reviewed helper should remain truthful when individual cache details are unavailable.
