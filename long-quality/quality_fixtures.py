"""Independent long archives with answer markers only at complete line boundaries."""
import hashlib
import json
import random
import string

from long_context import template_token_count

TEMPLATE_KWARGS = {"clear_thinking": False}
DEFINITIONS = [
    {"id": "tuning_retrieval", "split": "tuning", "kind": "retrieval", "seed": 674381},
    {"id": "tuning_checksum", "split": "tuning", "kind": "checksum", "seed": 876649},
    {"id": "heldout_retrieval", "split": "heldout", "kind": "retrieval", "seed": 1098949},
    {"id": "heldout_checksum", "split": "heldout", "kind": "checksum", "seed": 1382293},
]
KEYS = ("EARLY_KEY", "MIDDLE_KEY", "LATE_KEY")


class ExplicitTemplateTokenizer:
    def __init__(self, tokenizer):
        self.tokenizer = tokenizer

    def apply_chat_template(self, messages, **kwargs):
        return self.tokenizer.apply_chat_template(messages, **kwargs, **TEMPLATE_KWARGS)


def count_prompt(tokenizer, messages):
    return template_token_count(ExplicitTemplateTokenizer(tokenizer), messages)


def schema_for(kind):
    value_type = "string" if kind == "retrieval" else "integer"
    properties = {key: {"type": value_type} for key in ("early", "middle", "late")}
    if kind == "checksum":
        properties["checksum"] = {"type": "integer"}
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def make_fixture(tokenizer, definition, context_tokens=131072, max_tokens=8192, margin_tokens=128):
    target = context_tokens - max_tokens - margin_tokens
    if context_tokens > 131072 or max_tokens < 1 or margin_tokens < 0 or target < 1024:
        raise ValueError("Require <=131072 total tokens, positive output reserve, and >=1024 prompt budget")
    rng = random.Random(definition["seed"])
    kind = definition["kind"]
    if kind == "retrieval":
        values = ["".join(rng.choice(string.ascii_lowercase) for _ in range(16)) for _ in KEYS]
    elif kind == "checksum":
        values = [rng.randrange(11, 100) for _ in KEYS]
    else:
        raise ValueError("Unknown fixture kind")
    expected = dict(zip(("early", "middle", "late"), values))
    if kind == "checksum":
        expected["checksum"] = 3 * values[0] + 2 * values[1] + values[2]
    instruction = ("Locate the three ANSWER_RECORD lines labeled EARLY_KEY, MIDDLE_KEY, and LATE_KEY. "
                   "DATA lines are irrelevant. Return only one JSON object with keys early, middle, late, "
                   "using the corresponding recorded values.")
    if kind == "checksum":
        instruction = ("Locate the three integer ANSWER_RECORD values labeled EARLY_KEY, MIDDLE_KEY, and LATE_KEY. "
                       "DATA lines are irrelevant. Return only one JSON object with integer-valued fields early, middle, late, "
                       "and checksum, where checksum = 3*early + 2*middle + late.")
    prefix = f"Independent archive {definition['seed']}. {instruction}\nBEGIN ARCHIVE\n"
    suffix = "END ARCHIVE\n" + instruction + " Do not include an explanation or Markdown in the final answer.\n"
    markers = [f"ANSWER_RECORD|{key}|{json.dumps(value)}\n" for key, value in zip(KEYS, values)]
    rows = []

    def ensure_rows(count):
        for index in range(len(rows), count):
            tag = "".join(rng.choice(string.ascii_lowercase) for _ in range(12))
            rows.append(f"DATA {index:06d} | p={rng.randrange(1000000):06d} | q={rng.randrange(1000000):06d} | tag={tag}\n")

    def messages_for(count):
        ensure_rows(count)
        positions = [count * 5 // 100, count // 2, count * 95 // 100]
        parts, previous = [prefix], 0
        for position, marker in zip(positions, markers):
            parts += rows[previous:position]
            parts.append(marker)
            previous = position
        parts += rows[previous:count]
        parts.append(suffix)
        return [{"role": "user", "content": "".join(parts)}]

    # Whole-row binary search preserves complete records and marker boundaries.
    low, high = 0, max(128, target // 8)
    if count_prompt(tokenizer, messages_for(0)) > target:
        raise ValueError("Instructions alone exceed prompt budget")
    for _ in range(4):
        if count_prompt(tokenizer, messages_for(high)) > target:
            break
        high *= 2
    else:
        raise ValueError("Could not bracket prompt target; inspect tokenizer token counting")
    best_messages, best_count = messages_for(0), 0
    best_tokens = count_prompt(tokenizer, best_messages)
    while low <= high:
        middle = (low + high) // 2
        messages = messages_for(middle)
        tokens = count_prompt(tokenizer, messages)
        if tokens <= target:
            best_messages, best_count, best_tokens = messages, middle, tokens
            low = middle + 1
        else:
            high = middle - 1
    # A complete row may leave a small unused tail. Reject a materially short
    # archive instead of silently calling a smaller test near-limit.
    if target - best_tokens > 256:
        raise ValueError(f"Whole-row fitting left too much unused budget: {target - best_tokens}")
    content = best_messages[0]["content"]
    marker_positions = []
    for key, marker in zip(KEYS, markers):
        character = content.index(marker)
        if character and content[character - 1] != "\n":
            raise AssertionError("Answer marker is not at a line boundary")
        marker_positions.append({"key": key, "character_offset": character,
                                 "user_content_prefix_tokens": len(tokenizer.encode(content[:character], add_special_tokens=False)),
                                 "note": "User-text prefix count; excludes chat-template overhead."})
    return {**definition, "messages": best_messages, "expected": expected, "schema": schema_for(kind),
            "context_tokens": context_tokens, "max_tokens": max_tokens, "margin_tokens": margin_tokens,
            "prompt_target_tokens": target, "local_prompt_tokens": best_tokens,
            "data_row_count": best_count, "markers": marker_positions,
            "chat_template_kwargs": dict(TEMPLATE_KWARGS),
            "prompt_sha256": hashlib.sha256(content.encode()).hexdigest()}
