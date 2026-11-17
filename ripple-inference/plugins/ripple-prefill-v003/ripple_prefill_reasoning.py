"""Experimental parser-only candidate for vLLM 2deea9af98f5d26334fa98cde44df2db4a09ba72.

Not accepted for deployment. Ordinary requests retain the native Ripple behavior.
Only explicit assistant continuation inside an open <think> block changes state.
For JSON-schema requests, one XGrammar grammar covers reasoning and final JSON so
tokens spanning the </think>/JSON boundary cannot bypass validation.
"""

from __future__ import annotations

from collections.abc import Sequence
import json

from xgrammar.structural_tag import (
    AnyTextFormat,
    ConstStringFormat,
    JSONSchemaFormat,
    RegexFormat,
    SequenceFormat,
    StructuralTag,
)

from vllm.entrypoints.openai.chat_completion.protocol import ChatCompletionRequest
from vllm.parser.engine.adapters import ParserEngineReasoningAdapter
from vllm.parser.engine.parser_engine_config import ParserState
from vllm.parser.ripple import RippleParser
from vllm.reasoning import ReasoningParserManager
from vllm.sampling_params import StructuredOutputsParams

PARSER_NAME = "ripple_prefill_experimental"
EXPECTED_VLLM_COMMIT = "2deea9af98f5d26334fa98cde44df2db4a09ba72"
_ASSISTANT_HEADER = "<|im_start|>assistant\n"


def _open_prefill(content: object) -> bool:
    return (
        isinstance(content, str)
        and content.startswith("<think>")
        and "</think>" not in content
        and "<tool_call>" not in content
        and "<|im_end|>" not in content
    )


def _message_field(message, name):
    return message.get(name) if isinstance(message, dict) else getattr(message, name, None)


def _request_prefill(request) -> bool:
    if not isinstance(request, ChatCompletionRequest):
        return False
    if not request.continue_final_message or not request.messages:
        return False
    message = request.messages[-1]
    return _message_field(message, "role") == "assistant" and _open_prefill(
        _message_field(message, "content")
    )


def _combined_schema(schema: dict | bool) -> str:
    return StructuralTag(
        format=SequenceFormat(
            elements=[
                # Do not let AnyText swallow the delimiter or let the output
                # parser enter tool mode before the required reasoning close.
                AnyTextFormat(excludes=["</think>", "<tool_call>"]),
                ConstStringFormat(value="</think>"),
                RegexFormat(pattern=r"[ \t\r\n]*"),
                JSONSchemaFormat(json_schema=schema),
            ]
        )
    ).model_dump_json()


class PrefilledRippleParser(RippleParser):
    def __init__(self, *args, **kwargs):
        self._prefill_open = False
        super().__init__(*args, **kwargs)
        self._assistant_boundary_id = self.vocab.get("<|im_start|>")
        if self._assistant_boundary_id is None:
            raise ValueError("Ripple prefill parser requires the pinned chat tokenizer")

    def _prompt_opens_reasoning(self, token_ids: Sequence[int]) -> bool:
        # Scan only to the latest turn boundary. This avoids decoding a 128K
        # history just to examine a short final assistant continuation.
        for pos in range(len(token_ids) - 1, -1, -1):
            if token_ids[pos] == self._assistant_boundary_id:
                text = self.model_tokenizer.decode(
                    [token_ids[i] for i in range(pos, len(token_ids))],
                    skip_special_tokens=False,
                )
                return text.startswith(_ASSISTANT_HEADER) and _open_prefill(
                    text[len(_ASSISTANT_HEADER) :]
                )
        return False

    def is_reasoning_end(self, input_ids: Sequence[int]) -> bool:
        # Pure prompt query. Core JSON grammar is independently marked as a
        # complete parser-produced grammar, not delayed by this return value.
        if self._prompt_opens_reasoning(input_ids):
            return False
        return super().is_reasoning_end(input_ids)

    def set_prompt_token_ids(self, prompt_token_ids: Sequence[int]) -> None:
        super().set_prompt_token_ids(prompt_token_ids)
        self._prefill_open = self._prompt_opens_reasoning(prompt_token_ids)

    def adjust_initial_state_from_prompt(self, prompt_token_ids: Sequence[int]) -> None:
        self.set_prompt_token_ids(prompt_token_ids)
        if self._prefill_open:
            self.initialize_streaming(initial_state=ParserState.REASONING)

    def _reset(self, initial_state=None) -> None:
        if initial_state is None and self._prefill_open:
            initial_state = ParserState.REASONING
        super()._reset(initial_state=initial_state)


@ReasoningParserManager.register_module(PARSER_NAME)
class PrefilledRippleReasoningAdapter(ParserEngineReasoningAdapter):
    _parser_engine_cls = PrefilledRippleParser

    def adjust_request(self, request):
        request = super().adjust_request(request)
        if not _request_prefill(request):
            return request

        # The candidate intentionally does not compose tool and final-answer
        # grammars. Ordinary native tool requests remain unchanged.
        if request.tools and request.tool_choice != "none":
            raise ValueError(
                "Experimental Ripple prefill mode does not compose tool grammars; "
                "use the ordinary Ripple request for tools."
            )

        params = request.extract_structured_outputs()
        if params is None:
            return request
        if params.json is None or any(
            getattr(params, name, None) is not None
            for name in ("regex", "choice", "grammar", "structural_tag")
        ):
            raise ValueError("Experimental Ripple prefill supports JSON schema only")
        if getattr(params, "json_object", False):
            raise ValueError("Use an explicit JSON schema for Ripple prefill mode")

        schema = json.loads(params.json) if isinstance(params.json, str) else params.json
        if not isinstance(schema, (dict, bool)):
            raise ValueError("Ripple prefill requires a JSON object or boolean schema")
        request.structured_outputs = StructuredOutputsParams(
            structural_tag=_combined_schema(schema)
        )
        request.response_format = None
        # This is the existing parser-adapter hook used for a grammar that
        # already contains its own reasoning phase. It forces whole-grammar
        # application from token zero while the output parser starts REASONING.
        request._grammar_from_parser = True
        return request

    def count_reasoning_tokens(self, token_ids: Sequence[int]) -> int:
        if self._parser_engine._prefill_open and not self._streaming_count_valid:
            if self._counting_parser_engine is None:
                self._counting_parser_engine = self._parser_engine_cls(
                    self.model_tokenizer, **self._parser_engine_kwargs
                )
            self._counting_parser_engine._prefill_open = True
        return super().count_reasoning_tokens(token_ids)
