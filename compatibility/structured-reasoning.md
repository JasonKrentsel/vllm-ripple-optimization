# Ripple reasoning with JSON-schema output

The observed zero reasoning tokens in the pinned vLLM structured-output test match its intentional parser behavior. They do **not** establish that Ripple tried reasoning and failed the checksum. In this pin, a normal JSON-schema request starts constrained decoding immediately, preventing the model from opening an unconstrained `<think>` section.

This is a source audit, not a new runtime result. No server, launcher, harness, or model files were changed.

## Exact sources

- vLLM `2deea9af98f5d26334fa98cde44df2db4a09ba72`.
- SGLang 0.5.19, commit `0bcd822377da7b5718e674eaf9c870d349424dd1`.
- Ricursive quantization-aware SGLang adapter `6a2221d3a54e5b364249b7eeccc1d98807666c09`.
- Red Hat target `b23d6f294102d2266a77f166bd0a35574579810b`.
- Target and staged vendor chat templates share SHA256 `877c2dbf365243dda14738ca250b31398059b35ffd91d4ed0ec68be45ca6ebd3`.

The template emits an assistant header without opening `<think>`. Its only thinking-related variable is `clear_thinking`, which controls retention of **historical** assistant reasoning. It does not consult `enable_thinking`, `thinking`, or `reasoning_effort` when beginning a new response. [Pinned target template](https://huggingface.co/RedHatAI/Ripple-65B-Preview-NVFP4/blob/b23d6f294102d2266a77f166bd0a35574579810b/chat_template.jinja).

## vLLM: ordinary JSON schema forces a direct answer

The Ripple parser configuration starts in `CONTENT`, explicitly sets `wait_for_reasoning=False`, and explains that structured output begins at the first token. It also discards `chat_template_kwargs` because this template has no thinking switch. Thus asking the model in prose to think first cannot overcome a JSON grammar that excludes the opening marker. [Ripple parser configuration](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/parser/ripple.py#L64).

The chat protocol resolves `reasoning_ended` using the parser; a true result activates constraints immediately. Although `reasoning_effort` can inject `enable_thinking` for templates supporting it, Ripple does not use either variable. `include_reasoning=True` permits returning reasoning; it does not force generation of reasoning. Setting it false explicitly makes structured generation start constrained. A thinking-token budget limits reasoning if active; it is not a thinking-mode switch. [Request resolution and template parameters](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/entrypoints/openai/chat_completion/protocol.py#L628).

**An assistant prefill alone is insufficient in this pin.** Ripple defines plain-text markers, without token-ID terminals. The generic parser's reasoning-end query searches token-ID boundaries; with no matching boundary and `wait_for_reasoning=False`, it returns true. Its prompt adjustment hook is a no-op, and its parsing state remains `CONTENT`. Appending an open `<think>` to the prompt therefore neither opens the grammar's reasoning phase nor correctly initializes the output parser. [Parser initialization and prompt handling](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/parser/engine/parser_engine.py#L178), [reasoning-end query](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/parser/engine/parser_engine.py#L733).

The structured-output engine supports delayed grammar application generally, including speculative tokens, but the Ripple parser selects immediate application. Changing `enable_in_reasoning` to true would also apply constraints immediately; it does not solve this issue. [Grammar boundary logic](https://github.com/vllm-project/vllm/blob/2deea9af98f5d26334fa98cde44df2db4a09ba72/vllm/v1/structured_output/__init__.py#L284).

Source verdict: **no supported request-only switch was found for separate unconstrained Ripple reasoning followed by ordinary `response_format.json_schema` in this exact vLLM configuration**. Existing direct JSON output and unstructured reasoning are separate capabilities. A parser change or a deliberately combined reasoning-and-answer grammar would be a new candidate requiring its own validation; neither was implemented or assumed successful here.

## SGLang: an explicit request path exists

The vendor Ripple detector declares `reasoning_default="explicit_thinking"`. It ignores `force_reasoning` for normal responses because the template does not open a reasoning block. For `continue_final_message`, however, it delegates to the base detector; that detector sees an open `<think>` in the previous assistant content and resumes inside reasoning. [Pinned vendor detector](https://huggingface.co/ricursiveAI/Ripple-65B-Preview-NVFP4/blob/6a2221d3a54e5b364249b7eeccc1d98807666c09/inference/local/ripple_format.py#L37), [base detector initialization](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/parser/reasoning_parser.py#L65).

The exact template matches none of SGLang's inferred thinking-toggle rules, so the request handler uses the detector fallback. For `explicit_thinking`, only `chat_template_kwargs.thinking` set to the JSON boolean `true` activates the request's reasoning mode. `enable_thinking:true` alone and `reasoning_effort:"high"` alone do not select this vendor mode. [Template detection rules](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/parser/template_detection.py#L147), [request-mode selection](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/openai/serving_chat.py#L2430).

That mode becomes `require_reasoning` for grammar initialization. The scheduler tokenizes the detector's closing marker as a sequence; the reasoner grammar wrapper leaves reasoning unconstrained until the **complete** closing sequence, then applies the inner JSON grammar. This path supports multi-token markers rather than relying on a dedicated special token. [Scheduler marker initialization](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/managers/scheduler.py#L906), [grammar wrapper state](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/constrained/reasoner_grammar_backend.py#L35).

Recommended **runtime-unverified** SGLang probe: retain the same user task and schema, append an assistant prefill, and add these fields:

```json
{
  "messages": [
    {"role": "user", "content": "The original fixed task goes here."},
    {"role": "assistant", "content": "<think>\n"}
  ],
  "continue_final_message": true,
  "chat_template_kwargs": {"thinking": true, "clear_thinking": false},
  "separate_reasoning": true,
  "stream_reasoning": true,
  "stream": true,
  "return_spec_tokens_details": true,
  "response_format": {
    "type": "json_schema",
    "json_schema": {
      "name": "answer",
      "strict": true,
      "schema": {
        "type": "object",
        "properties": {"answer": {"type": "integer"}},
        "required": ["answer"],
        "additionalProperties": false
      }
    }
  }
}
```

Use the real task's schema, model, sampling controls, and sufficient output budget. The assistant prefill is important: `thinking:true` by itself defers the grammar but does not make this Jinja template open a reasoning block. If the model then answers directly without a closing marker, it could remain in the unconstrained phase. Conversely, a prefill without `thinking:true` would leave the JSON grammar active too early. The combination aligns prompt, grammar, and output parser. [Assistant continuation rendering](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/entrypoints/openai/serving_chat.py#L1352), [continuation passed to detector](https://github.com/sgl-project/sglang/blob/0bcd822377da7b5718e674eaf9c870d349424dd1/python/sglang/srt/parser/reasoning_parser.py#L1998).

## Capability and quality assessment

| Interaction | Pinned vLLM | Pinned SGLang vendor path |
|---|---|---|
| Direct JSON-schema final | Existing observed test; first-token constraint is expected | Source-supported; runtime gate required |
| Unstructured optional reasoning | Existing observed reasoning response | Source-supported; runtime gate required |
| Separate reasoning then ordinary JSON schema | No request-only switch found; explicit limitation | Explicit thinking + assistant continuation is source-supported; unverified |
| Speculation during reasoning-to-JSON transition | Generic engine mechanism exists, but Ripple request state blocks this test | Must test the exact vendor path and full closing-marker transition |

Before judging checksum quality, run a fixed short reasoning-plus-schema probe and confirm nonempty reasoning deltas, a valid final JSON object, a normal finish, and speculative statistics. Then test the original checksum workload with a matched **reasoning-enabled** condition. A forced direct JSON run can remain a useful separate benchmark, but must not be compared to an unconstrained reasoning run as if they exercise the same mode. Parsing a valid schema does not establish arithmetic accuracy; visible reasoning does not guarantee it either.

For the vLLM checksum question without changing the baseline, an unconstrained reasoning run followed by offline validation of its final JSON can isolate the model's arithmetic behavior. That is a quality diagnostic, **not** proof of schema-constrained reasoning support. Any new combined grammar or parser candidate must be recorded separately from baseline004.
