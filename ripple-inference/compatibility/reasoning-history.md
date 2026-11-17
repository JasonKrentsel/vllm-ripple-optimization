# Ripple reasoning-history retention

**Keep the harness's shared request field `message.reasoning_content`. It is accepted and rendered by both pinned engines. No field-name change is needed.** The vLLM response field `delta.reasoning` is a wire-output difference, not evidence that replay must use the same name.

Scope: vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`, SGLang0.5.19 at `0bcd822377da7b5718e674eaf9c870d349424dd1`, target revision `b23d6f294102d2266a77f166bd0a35574579810b`, staged vendor parser at `6a2221d3a54e5b364249b7eeccc1d98807666c09`. This is source inspection, plus local template hash comparison. No server or harness was modified; no new inference request was executed by this agent.

## Exact data path

| Stage | vLLM pinned nightly | SGLang0.5.19 |
|---|---|---|
| Parsed response output | `reasoning` | `reasoning_content` |
| Shared harness storage/replay | `reasoning_content` | `reasoning_content` |
| Request validation | Pops deprecated reasoning_content and sets reasoning when canonical reasoning is absent | Declares reasoning_content as Optional[str] on assistant/generic messages |
| Template conversation | Explicitly adds BOTH reasoning and reasoning_content with the same text | model_dump preserves reasoning_content; string-content preprocessing preserves non-null fields |
| Ripple Jinja consumption | Reads reasoning_content | Reads reasoning_content |

vLLM's request normalizer intentionally accepts the legacy field. If both aliases are supplied with different values, the canonical `reasoning` value wins; sending two aliases is unnecessary and risks disagreement. [Request normalizer](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/openai/chat_completion/protocol.py#L582)

After validation, vLLM's assistant-message renderer copies canonical reasoning into both fields. The compatibility alias is therefore available to this checkpoint's older template. The HF renderer subsequently passes that conversation to `apply_chat_template`. [Message rendering](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/renderers/chat_utils/chat_message.py#L655), [HF template call](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/renderers/hf.py#L930)

SGLang declares `reasoning_content` directly, dumps request message models to dictionaries, preserves that non-null field while processing string content, and passes the resulting messages to the HF template. Its generic message model does not declare `reasoning` or map that alias. Pydantic's default extra-field behavior can discard a `reasoning`-only input. **Do not normalize shared replay to `reasoning` alone.** [Request message schema](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/openai/protocol.py#L689), [message dumping and rendering](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/openai/serving_chat.py#L1230), [string preprocessing](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/parser/jinja_template_utils.py#L147)

## Exact template behavior

The Red Hat target's chat_template.jinja and the staged SGLang template are byte-identical:

```text
SHA256 877c2dbf365243dda14738ca250b31398059b35ffd91d4ed0ec68be45ca6ebd3
```

For an assistant message, the template prepends the stored reasoning inside a newline-framed think block when reasoning_content is nonempty, clear_thinking is not true, and content does not already begin with a think marker after leading whitespace. This occurs before the tool-call branch, so reasoning is retained for both ordinary assistant answers and assistant tool calls with null/empty visible content. [Pinned target template](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/chat_template.jinja#L17)

The vLLM Ripple parser treats framing newlines as part of the marker syntax. The staged SGLang parser also removes the corresponding framing newline when separating reasoning from content. Preserve the returned reasoning string exactly; do not add manual think markers or strip arbitrary whitespace in the harness. The template reconstructs the framing. [vLLM parser](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/parser/ripple.py#L57), [vendor SGLang parser](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-NVFP4/blob/6a2221d3a54e5b364249b7eeccc1d98807666c09/inference/local/ripple_format.py)

`clear_thinking` controls retention of prior reasoning, not whether the next answer reasons. The current template defaults it to false. Generic `enable_thinking` flags do not automatically provide a Ripple generation-mode switch; vLLM's Ripple parser explicitly notes the absence of that switch.

## Shared normalization recommendation

The current harness behavior is correct: consume either response alias, concatenate chunks in order, store only reasoning_content, and replay that message along with the real tool result or subsequent user turn. A canonical message can be:

```json
{
  "role": "assistant",
  "content": null,
  "reasoning_content": "HISTORY_SENTINEL_RIPPLE_001",
  "tool_calls": [
    {
      "id": "call_1",
      "type": "function",
      "function": {"name": "lookup", "arguments": "{\"key\":\"example\"}"}
    }
  ]
}
```

For reproducibility, I recommend explicitly merging `chat_template_kwargs: {"clear_thinking": false}` into both engines' benchmark requests. This pins the intended retention behavior against future server-default changes. It is the only recommended shared request change; it has not been applied here. Record it in the benchmark configuration.

Optional guard: if a single output delta contains both nonempty aliases and their values differ, fail or flag the response instead of silently choosing one. Equal aliases should be consumed once. The pinned engines normally emit only their respective field.

Do not pre-wrap reasoning into content and also retain the separate field. Although this template has a duplicate-marker guard, that would blur content/reasoning metrics and make clear_thinking behavior inconsistent. Do not send a historical assistant message as the final message while expecting ordinary next-turn behavior: SGLang's last-assistant handling has continuation semantics. For normal tool loops, append the tool response; for ordinary conversation, append the next user message.

## Runtime proof still needed

A correct answer after a tool call alone does not prove retained reasoning. Use a controlled synthetic sentinel in the historical reasoning field, then inspect the actual rendered/tokenized prompt:

1. Submit the same request to each engine's message-aware tokenize endpoint with clear_thinking=false. Include one assistant tool call plus tool result and one ordinary assistant answer plus a new user question.
2. Decode returned token IDs using the pinned tokenizer with skip_special_tokens=false. Assert the sentinel occurs exactly once, inside one correctly framed think block, before that assistant's content/tool call.
3. Repeat with clear_thinking=true. With separate reasoning and no inline think block in content, the sentinel must disappear. This negative control distinguishes real retention from a coincidental token-count difference.
4. Compare the two decoded rendered prompts and token IDs, including tool argument JSON normalization and framing. Save both endpoint responses and template/tokenizer hashes.

SGLang's `/v1/tokenize` (alias `/tokenize`) accepts messages, tools, and chat_template_kwargs and converts them to its real ChatCompletionRequest. This can validate preprocessing without generating model tokens. Verify the installed vLLM tokenize endpoint schema before issuing its equivalent request. [SGLang tokenize schema](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/openai/protocol.py#L1444)

Final classification: **source-supported shared reasoning-history retention; runtime prompt-retention proof pending.**
