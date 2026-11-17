"""CPU-only regressions for Transformers chat-template token container shapes."""
from collections import UserDict
import unittest

from long_context import make_context, template_token_count


class BatchEncodingEquivalent(UserDict):
    """A Mapping with two keys, intentionally not a dict."""


class ArrayEquivalent:
    def __init__(self, values):
        self.values = values

    def tolist(self):
        return self.values


class ReturningTokenizer:
    def __init__(self, result):
        self.result = result

    def apply_chat_template(self, messages, **kwargs):
        return self.result


class MappingCharacterTokenizer:
    def encode(self, text, **kwargs):
        return [ord(c) for c in text]

    def decode(self, ids, **kwargs):
        return "".join(chr(i) for i in ids)

    def apply_chat_template(self, messages, **kwargs):
        ids = self.encode("USER:" + messages[0]["content"] + "ASSISTANT:")
        return BatchEncodingEquivalent({"input_ids": [ids], "attention_mask": [[1] * len(ids)]})


class TokenShapeTests(unittest.TestCase):
    def test_mapping_is_counted_by_input_ids_not_mapping_keys(self):
        value = BatchEncodingEquivalent({"input_ids": list(range(137)), "attention_mask": [1] * 137})
        self.assertNotIsInstance(value, dict)
        self.assertEqual(len(value), 2)
        self.assertEqual(template_token_count(ReturningTokenizer(value), []), 137)

    def test_flat_and_singleton_batched_ids(self):
        for value in [[], [1, 2, 3], [[1, 2, 3]], {"input_ids": [1, 2, 3]},
                      BatchEncodingEquivalent({"input_ids": [[1, 2, 3]], "attention_mask": [[1, 1, 1]]}),
                      ArrayEquivalent([[1, 2, 3]]), {"input_ids": ArrayEquivalent([1, 2, 3])}]:
            with self.subTest(value=type(value).__name__):
                self.assertEqual(template_token_count(ReturningTokenizer(value), []), 0 if value == [] else 3)

    def test_multiple_conversations_and_invalid_ids_rejected(self):
        for value in [[[1, 2], [3, 4]], "123", ["123"], [[1, "bad"]], [[[1, 2]]]]:
            with self.subTest(value=value), self.assertRaises((ValueError, TypeError)):
                template_token_count(ReturningTokenizer(value), [])

    def test_mapping_filler_reaches_near_target_and_is_independent(self):
        tokenizer = MappingCharacterTokenizer()
        first = make_context(tokenizer, 4096, 123)
        second = make_context(tokenizer, 4096, 456)
        for result in (first, second):
            self.assertGreaterEqual(result["prompt_tokens"], 4080)
            self.assertLessEqual(result["prompt_tokens"], 4096)
            self.assertEqual(result["prompt_tokens"], template_token_count(tokenizer, result["messages"]))
        self.assertNotEqual(first["messages"], second["messages"])

    def test_materially_undersized_template_is_not_silently_accepted(self):
        class Undersized(MappingCharacterTokenizer):
            def encode(self, text, **kwargs):
                # Enough filler to reach the exhaustion branch without crossing
                # its upper bound; a broken template always reports 100 tokens.
                return [65] * (len(text) * 20)

            def apply_chat_template(self, messages, **kwargs):
                return {"input_ids": list(range(100))}

        with self.assertRaisesRegex(ValueError, "after 12 adjustments"):
            make_context(Undersized(), 4096, 123)


if __name__ == "__main__":
    unittest.main()
