"""CPU-only exact-token preparation with already installed tokenizer files."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "bench-v2"))
from ripple_bench import get_tokenizer
from workloads import local_count
from context_fixtures import CAP, TARGETS, messages


def fit(tokenizer, category, seed, target):
    def render(n):
        value = messages(category, seed, n)
        return value, local_count(tokenizer, value)
    base, base_count = render(0)
    if base_count > target:
        raise ValueError("Meaningful required records exceed selected context")
    _, pilot = render(64)
    high = max(128, int((target - base_count) / max(1, (pilot - base_count) / 64) * 1.1) + 64)
    while render(high)[1] <= target:
        high *= 2
        if high > target:
            raise ValueError("Could not bracket actual document token target")
    low, best, count = 0, base, base_count
    while low <= high:
        middle = (low + high) // 2
        candidate, size = render(middle)
        if size <= target:
            best, count, low = candidate, size, middle + 1
        else:
            high = middle - 1
    if not 0 <= target - count <= 128 or count + CAP > 131072:
        raise ValueError("Actual tokenizer fitting failed bounds")
    return best, count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--contexts", default="4k,32k,64k,114k")
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use fresh preparation output")
    tokenizer = get_tokenizer(args.tokenizer)
    args.output.mkdir(parents=True)
    groups, prepared = [], {}
    for context in args.contexts.split(","):
        target = TARGETS[context]
        for category, prefix in (("general", "distributed_general"), ("coding", "repository_coding")):
            for lane in (0, 1):
                seed = int(hashlib.sha256(f"context-v001:{category}:{context}:{lane}:20261117".encode()).hexdigest()[:10], 16)
                text, count = fit(tokenizer, category, seed, target)
                task = {"id": f"{prefix}-{seed}", "category": category, "checker": "external", "max_tokens": CAP}
                prepared[lane] = {"task": task, "messages": text, "max_tokens": CAP, "local_prompt_tokens": count, "seed": seed}
            for concurrency in (1, 2):
                group = {"id": f"meaningful-{category}-{context}-c{concurrency}", "category": category, "context": context,
                         "concurrency": concurrency, "repeat": 0, "target_prompt_tokens": target,
                         "requests": [prepared[lane] for lane in range(concurrency)]}
                groups.append(group)
                (args.output / (group["id"] + ".json")).write_text(json.dumps([group], indent=2) + "\n", encoding="utf-8")
    (args.output / "all-prepared.json").write_text(json.dumps(groups, indent=2) + "\n", encoding="utf-8")
    files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in args.output.glob("*.json")}
    source = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob("*.py")}
    token_files = {name: hashlib.sha256((Path(args.tokenizer) / name).read_bytes()).hexdigest() for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja")}
    (args.output / "prepared-audit.json").write_text(json.dumps({"groups": len(groups), "requests": sum(len(g["requests"]) for g in groups),
       "prepared_sha256": files, "source_sha256": source, "tokenizer_sha256": token_files, "cap": CAP,
       "counts": [{"id": g["id"], "prompt_tokens": [r["local_prompt_tokens"] for r in g["requests"]]} for g in groups]}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"groups": len(groups), "requests": sum(len(g["requests"]) for g in groups)}))


if __name__ == "__main__":
    main()
