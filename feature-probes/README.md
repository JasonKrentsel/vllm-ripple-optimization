# Synthetic Ripple reasoning-retention probe

Standalone probe; no frozen harness changes. Only the primary agent should run against the live servers. It sends12 tokenize requests, no completion/generation requests, and decodes returned IDs with the exact local tokenizer.json using skip_special_tokens=False. It does not load model weights, call CUDA, or execute HF remote code. Runtime dependency: the `tokenizers` package already present in either serving environment; HTTP uses Python's standard library.

Example, with the private key already present in the process environment:

```sh
python probe_reasoning_history.py \
  --base-url http://127.0.0.1:8000 --model YOUR_SERVED_MODEL \
  --tokenizer /workspace/models/TARGET --template /workspace/models/TARGET/chat_template.jinja \
  --label vllm --output /workspace/results/reasoning-retention-vllm
```

Repeat with the SGLang port/model and a different output directory. `--base-url` accepts a root URL or a conventional trailing /v1 URL. The probe tries /tokenize and falls back to /v1/tokenize only on404/405. It reads VLLM_API_KEY by default; `--api-key-env SGLANG_API_KEY` selects another private environment variable. Never pass a key value on the command line. Headers are not saved or printed; known-key redaction also applies to errors/artifacts. Do not reuse a directory containing report.json.

```sh
python probe_reasoning_history.py --compare \
  /workspace/results/reasoning-retention-vllm/report.json \
  /workspace/results/reasoning-retention-sglang/report.json \
  --output /workspace/results/reasoning-retention-comparison
```

The cross-engine comparison requires passing primary retention checks, identical tokenizer hashes, identical comparable requests (excluding model alias), identical decoded prompt hashes, and identical token-ID hashes. Exit0 means pass,1 means a completed probe/comparison failed,2 means setup failure. Each run saves request/response JSON, decoded prompts, hashes, sentinel counts, exact-frame checks, and report.json. Supplied template hashes are labeled as local evidence rather than proof of the live server's template.

**Important endpoint distinction:** pinned vLLM's TokenizeChatRequest does not run ChatCompletionRequest's legacy reasoning_content→reasoning normalization. The ordinary Ripple tokenize path calls preprocess_chat directly. Therefore a reasoning_content-only failure on /tokenize must not be called a chat-completion retention failure. The source-audited chat path still accepts that field.

The probe separates three alias modes, all with ordinary and tool-call history and clear_thinking=false/true:

- compat_both: identical reasoning and reasoning_content strings sent to both engines. These four cases determine final_pass and enable identical-payload render parity.
- reasoning_content_only: diagnostic of the field actually used by the frozen harness. A vLLM tokenize-only alias difference is expected from source and requires interpretation.
- reasoning_only: diagnostic of vLLM's canonical field. SGLang may discard it because its request message declares reasoning_content.

The retained synthetic sentinel must occur once at the start of the historical assistant's exactly framed think block. Under clear_thinking=true it must vanish. Visible prior answers, tool calls with object-valued arguments, real-shaped tool responses, and the new assistant generation prefix must remain. These checks prove rendering behavior, not reasoning quality or speculative-decoding correctness. Optional --strict-tools renders a strict:true tool definition; it is not a constrained-generation test.

To independently close the chat API normalization step, inspect or invoke each installed ChatCompletionRequest parser with the harness's legacy-only message and compare its resulting conversation to the validated compat_both tokenize rendering. Do not change the frozen harness to both aliases solely because /tokenize differs.

Source snapshots of vLLM's pinned tokenize schema/serving route are included locally. The earlier source audit is outputs/compatibility/reasoning-history.md. Local classifier tests use synthetic strings only; they do not claim a live engine pass.
