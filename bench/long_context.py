"""Deterministic independent long contexts, measured with the actual local template."""
import random
import string


def template_token_count(tokenizer, messages):
    ids = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True)
    if isinstance(ids, dict):
        ids = ids["input_ids"]
    return len(ids)


def make_context(tokenizer, target_prompt_tokens, seed):
    rng = random.Random(seed)
    alphabet = string.ascii_lowercase
    values = ["".join(rng.choice(alphabet) for _ in range(18)) for _ in range(3)]
    prefix = f"Independent archive {seed}. Use only this archive.\nEARLY_KEY={values[0]}\n"
    middle = f"\nMIDDLE_KEY={values[1]}\n"
    suffix = (f"\nLATE_KEY={values[2]}\nEnd of archive. Retrieve the values of EARLY_KEY, MIDDLE_KEY, LATE_KEY. "
              "Return them in that order as ANSWER=value|value|value. Then explain the archive record format.\n")
    rows = []
    # Unique records across seeds prevent shared-prefix capacity illusions.
    for i in range(max(100, target_prompt_tokens // 14)):
        code = "".join(rng.choice(alphabet) for _ in range(20))
        rows.append(f"entry {i}: name={code}; count={rng.randrange(1000000)}; segment={rng.randrange(1000000)}\n")
    ids = tokenizer.encode("".join(rows), add_special_tokens=False)
    if len(ids) < target_prompt_tokens:
        raise ValueError("Insufficient deterministic filler generated")
    count = target_prompt_tokens - 200
    for _ in range(12):
        left = tokenizer.decode(ids[:count // 2], skip_special_tokens=False)
        right = tokenizer.decode(ids[count // 2:count], skip_special_tokens=False)
        messages = [{"role": "user", "content": prefix + left + middle + right + suffix}]
        actual = template_token_count(tokenizer, messages)
        if target_prompt_tokens - 16 <= actual <= target_prompt_tokens:
            return {"messages": messages, "prompt_tokens": actual, "seed": seed,
                    "expected": "ANSWER=" + "|".join(values)}
        count += target_prompt_tokens - actual
        if count <= 0 or count > len(ids):
            raise ValueError("Could not fit filler into token budget")
    if actual > target_prompt_tokens:
        raise ValueError("Template token budget exceeded after adjustment")
    return {"messages": messages, "prompt_tokens": actual, "seed": seed,
            "expected": "ANSWER=" + "|".join(values)}
