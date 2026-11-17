"""CPU-only audit of the eight frozen speed-bench groups; no endpoint calls."""
import argparse
from collections.abc import Mapping
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True


def token_ids(tokenizer, messages):
    value = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True, clear_thinking=False)
    if isinstance(value, Mapping):
        value = value["input_ids"]
    if hasattr(value, "tolist"):
        value = value.tolist()
    if value and isinstance(value[0], (list, tuple)):
        if len(value) != 1:
            raise ValueError("Unexpected multi-row tokenization")
        value = value[0]
    if not isinstance(value, (list, tuple)) or not all(type(item) is int for item in value):
        raise ValueError("Unexpected tokenizer output")
    return list(value)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="Existing ripple-opt tree containing bench-v2")
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("--output", required=True, help="Fresh audit JSON; never overwrite")
    parser.add_argument("prepared", nargs=4, help="General, coding, short scheduling, long scheduling prepared files")
    args = parser.parse_args()
    destination = Path(args.output)
    if destination.exists():
        raise ValueError("Use a fresh audit path")
    sys.path.insert(0, str(Path(args.root) / "bench-v2"))
    from ripple_bench import get_tokenizer
    tokenizer = get_tokenizer(args.tokenizer)
    expected = {(category, "short", concurrency) for category in ("general", "coding") for concurrency in (1, 2)}
    expected |= {("reasoning", context, 2) for context in ("short", "32k", "128k")}
    expected.add(("reasoning", "short", 1))
    seen, records, shared_messages, errors = set(), [], {}, []
    for path_string in args.prepared:
        path = Path(path_string)
        for group in json.loads(path.read_text(encoding="utf-8")):
            key = (group["category"], group["context"], group["concurrency"])
            if key in seen or key not in expected or group["repeat"] != 0:
                errors.append(f"Unexpected/duplicate group: {group['id']}")
            seen.add(key)
            sequences, requests = [], []
            for lane, request in enumerate(group["requests"]):
                ids = token_ids(tokenizer, request["messages"])
                sequences.append(ids)
                count, cap = len(ids), request["max_tokens"]
                expected_cap = {"general": 8192, "coding": 8192, "reasoning": 16384}[group["category"]]
                if count != request["local_prompt_tokens"] or cap != expected_cap or count + cap > 131072:
                    errors.append(f"Token count/cap mismatch: {group['id']} lane {lane}")
                if group["category"] == "reasoning" and request["task"]["id"] != "reasoning_v2_schedule_6jobs":
                    errors.append("A non-scheduling reasoning task entered the selected matrix")
                if group["context"] in ("32k", "128k"):
                    target = 32768 if group["context"] == "32k" else 131072 - cap - 128
                    if not target - 256 <= count <= target:
                        errors.append(f"Prompt bucket mismatch: {group['id']} lane {lane}")
                message_hash = digest(request["messages"])
                shared_messages.setdefault(message_hash, []).append({"group": group["id"], "lane": lane})
                requests.append({"lane": lane, "task_id": request["task"]["id"], "prompt_tokens": count,
                                 "max_tokens": cap, "total_reserved_tokens": count + cap,
                                 "messages_sha256": message_hash, "token_ids_sha256": digest(ids)})
            if len(requests) != group["concurrency"]:
                errors.append(f"Request/concurrency mismatch: {group['id']}")
            common = None
            if len(sequences) == 2:
                common = next((index for index, pair in enumerate(zip(*sequences)) if pair[0] != pair[1]), min(map(len, sequences)))
                if common >= 256 or requests[0]["messages_sha256"] == requests[1]["messages_sha256"]:
                    errors.append(f"Unexpected large shared c2 prefix: {group['id']} ({common} tokens)")
            records.append({"id": group["id"], "requests": requests, "c2_common_token_prefix": common})
    if seen != expected:
        errors.append("Prepared group set does not equal the exact eight-group plan")
    report = {"pass": not errors, "errors": errors, "groups": records,
              "cross_group_identical_messages": [locations for locations in shared_messages.values() if len(locations) > 1],
              "prepared_sha256": {str(path): hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in args.prepared},
              "tokenizer_sha256": {name: hashlib.sha256((Path(args.tokenizer) / name).read_bytes()).hexdigest()
                                     for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja")},
              "audit_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "scope": "Local tokenizer and fixture identity only; no server tokenizer/template equivalence, cache state, GPU memory or runtime overlap validation."}
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pass": report["pass"], "groups": len(records), "requests": sum(len(row["requests"]) for row in records), "errors": errors}))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
