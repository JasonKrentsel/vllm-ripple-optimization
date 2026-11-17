"""Useful deterministic generation workloads and independent context padding."""
import copy
import json
from pathlib import Path
import random
import string

from long_context import template_token_count


def builtin_general(seed):
    rng = random.Random(seed)
    records = [[f"I{i:03d}", rng.choice(["Ada", "Bo", "Mira", "Noor", "Rae", "Tao"]),
                rng.choice(["north", "south", "east", "west"])] for i in range(96)]
    expected = "\n".join(",".join(record) for record in records)
    rng.shuffle(records)
    prompt = ("Normalize this catalog. Each input line is id|owner|region. Return all 96 records sorted by id, "
              "one CSV line id,owner,region per record. Preserve exact values. No header, spaces around commas, Markdown, or commentary.\n"
              + "\n".join("|".join(record) for record in records))
    return {"id": "catalog_normalization_96", "category": "general", "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 4096, "checker": "exact", "expected": expected}


def builtin_code(tasks_path):
    tasks = json.loads(Path(tasks_path).read_text(encoding="utf-8"))
    selected = [task for task in tasks if task["category"] == "coding" and task["split"] == "tuning"]
    if len(selected) != 4:
        raise ValueError("Expected four fixed tuning coding exercises")
    contracts = [task["prompt"].replace("Read the file, edit it, run tests, and repair failures before finishing.", "") for task in selected]
    prompt = ("Implement all four functions below in one complete Python module. Return only Python source. "
              "No imports, attribute access, decorators, or top-level executable code. Use function definitions, loops, indexing, "
              "comprehensions, and safe builtins. Do not mutate inputs. List concatenation is available instead of append.\n\n"
              + "\n\n".join(contracts) + "\n\nThese initial implementations are defective:\n"
              + "\n".join(task["initial"] for task in selected))
    return {"id": "utility_module_four_repairs", "category": "coding", "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 8192, "checker": "python_tests", "test_tasks": selected}


def local_count(tokenizer, messages):
    class Template:
        def apply_chat_template(self, messages, **kwargs):
            return tokenizer.apply_chat_template(messages, **kwargs, clear_thinking=False)
    return template_token_count(Template(), messages)


def add_context(tokenizer, messages, context, max_tokens, seed):
    messages = copy.deepcopy(messages)
    user = max(i for i, message in enumerate(messages) if message["role"] == "user")
    original = messages[user]["content"]
    if not isinstance(original, str):
        raise ValueError("Speed workloads require text-only user content")
    prefix = f"Independent input archive {seed}.\n"
    if context == "short":
        messages[user]["content"] = prefix + original
        count = local_count(tokenizer, messages)
        if count + max_tokens > 131072:
            raise ValueError("Short workload plus reserve exceeds context")
        return messages, count
    target = {"8k": 8192, "32k": 32768, "128k": 131072 - max_tokens - 128}[context]
    if target < 1024:
        raise ValueError("Insufficient prompt reserve")
    rng = random.Random(seed)
    rows = []
    def render(count):
        for index in range(len(rows), count):
            tag = "".join(rng.choice(string.ascii_lowercase) for _ in range(12))
            rows.append(f"BACKGROUND {index:06d} code={tag} count={rng.randrange(1000000):06d}\n")
        messages[user]["content"] = (prefix + "Ignore the background records; perform only the TASK after END BACKGROUND.\n"
                                      + "".join(rows[:count]) + "END BACKGROUND\nTASK:\n" + original)
        return local_count(tokenizer, messages)
    base = render(0)
    if base > target:
        raise ValueError("Unpadded task exceeds requested prompt bucket")
    lo, hi, best, best_tokens = 0, max(128, target // 8), 0, base
    if render(hi) <= target:
        raise ValueError("Could not bracket prompt target")
    while lo <= hi:
        middle = (lo + hi) // 2
        count = render(middle)
        if count <= target:
            best, best_tokens, lo = middle, count, middle + 1
        else:
            hi = middle - 1
    render(best)
    if target - best_tokens > 256 or best_tokens + max_tokens > 131072:
        raise ValueError("Context fitting did not meet prompt/window bounds")
    return messages, best_tokens
