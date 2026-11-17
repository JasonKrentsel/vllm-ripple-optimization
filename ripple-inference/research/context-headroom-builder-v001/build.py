"""Create selected context fixtures with only the outer output cap increased.

Offline stdlib-only tool. Never infers selection or edits original prepared files.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re

OLD_CAP, NEW_CAP, WINDOW = 4096, 16384, 131072
GROUP = re.compile(r"meaningful-(general|coding)-(4k|32k|64k|114k)-c([12])")
TARGETS = {"4k": 4096, "32k": 32768, "64k": 65536, "114k": 114688}
HEX = re.compile(r"[0-9a-f]{64}")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_pinned(path, expected):
    if not isinstance(expected, str) or not HEX.fullmatch(expected):
        raise ValueError("Expected explicit lowercase SHA256")
    raw = Path(path).read_bytes()
    if sha(raw) != expected:
        raise ValueError("Input hash differs: " + str(path))
    return raw, json.loads(raw)


def encode(value):
    return (json.dumps(value, indent=2, ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8")


def differences(a, b, path=""):
    if type(a) is not type(b):
        return [{"path": path, "before": a, "after": b}]
    if isinstance(a, dict):
        if set(a) != set(b):
            raise ValueError("Unexpected key addition/removal")
        return [change for key in a for change in differences(a[key], b[key], path + "/" + str(key))]
    if isinstance(a, list):
        if len(a) != len(b):
            raise ValueError("Unexpected list length change")
        return [change for i, (x, y) in enumerate(zip(a, b)) for change in differences(x, y, path + "/" + str(i))]
    return [] if a == b else [{"path": path, "before": a, "after": b}]


def build(prepared, output, parent_sha, source_lock, lock_sha, selection, selection_sha):
    prepared, output = Path(prepared).resolve(), Path(output).resolve()
    if output.exists() or output.is_relative_to(prepared):
        raise ValueError("Use a new output directory outside the original prepared root")
    _, audit = read_pinned(prepared / "prepared-audit.json", parent_sha)
    _, lock = read_pinned(source_lock, lock_sha)
    selection_bytes, selected = read_pinned(selection, selection_sha)
    if not isinstance(selected, list) or not selected or any(not isinstance(x, str) or not GROUP.fullmatch(x) for x in selected):
        raise ValueError("Selection must be a nonempty ordered JSON list of original group IDs")
    if len(set(selected)) != len(selected):
        raise ValueError("Duplicate selection")
    if audit.get("cap") != OLD_CAP or lock.get("schema_version") != "context-source-lock-v001":
        raise ValueError("Expected original4096 context audit and frozen context source lock")
    for name, expected in audit["source_sha256"].items():
        if not isinstance(name, str) or Path(name).name != name or lock["files"].get("context-matrix-v001/" + name) != expected:
            raise ValueError("Preparation source does not match frozen source lock: " + name)
    if not audit["source_sha256"] or set(audit["tokenizer_sha256"]) != {"tokenizer.json", "tokenizer_config.json", "chat_template.jinja"}:
        raise ValueError("Incomplete source/tokenizer identity")
    if any(not isinstance(v, str) or not HEX.fullmatch(v) for v in audit["tokenizer_sha256"].values()):
        raise ValueError("Malformed tokenizer identity")
    source_files = audit["prepared_sha256"]
    originals = {}
    for name, expected in source_files.items():
        if not isinstance(name, str) or Path(name).name != name or (name != "all-prepared.json" and not GROUP.fullmatch(name.removesuffix(".json"))):
            raise ValueError("Unsafe/unexpected original prepared filename")
        raw, value = read_pinned(prepared / name, expected)
        originals[name] = value
    all_groups = originals["all-prepared.json"]
    if not isinstance(all_groups, list) or len(all_groups) != audit["groups"]:
        raise ValueError("Original aggregate group count differs")
    by_id = {g["id"]: g for g in all_groups}
    count_rows = {r["id"]: r["prompt_tokens"] for r in audit["counts"]}
    if len(by_id) != len(all_groups) or set(by_id) != set(count_rows) or len(count_rows) != len(audit["counts"]):
        raise ValueError("Original group/count identities differ")
    if set(source_files) != {name + ".json" for name in by_id} | {"all-prepared.json"}:
        raise ValueError("Original per-group source closure differs")
    if sum(len(g["requests"]) for g in all_groups) != audit["requests"]:
        raise ValueError("Original request count differs")
    outputs, changes, result_groups, counts = {}, [], [], []
    for group_id in selected:
        if group_id not in by_id:
            raise ValueError("Selected group absent from original audit: " + group_id)
        filename = group_id + ".json"
        old = originals[filename]
        if old != [by_id[group_id]]:
            raise ValueError("Per-group and original aggregate data differ")
        value = copy.deepcopy(old)
        g = value[0]
        match = GROUP.fullmatch(group_id)
        if (g["category"] != match[1] or g["context"] != match[2]
                or type(g["concurrency"]) is not int or g["concurrency"] != int(match[3])
                or len(g["requests"]) != g["concurrency"] or g["target_prompt_tokens"] != TARGETS[match[2]]):
            raise ValueError("Group metadata differs from selected identity")
        lane_counts = []
        for request in g["requests"]:
            prompt = request["local_prompt_tokens"]
            if type(request["max_tokens"]) is not int or request["max_tokens"] != OLD_CAP:
                raise ValueError("Expected original outer4096 cap")
            if (type(prompt) is not int or not 0 <= g["target_prompt_tokens"] - prompt <= 128
                    or prompt + NEW_CAP > WINDOW):
                raise ValueError("Prompt plus16384 cap exceeds context or original count bounds")
            if request["task"].get("max_tokens") != OLD_CAP or request["task"].get("checker") != "external":
                raise ValueError("Expected unchanged frozen external-checker task metadata")
            request["max_tokens"] = NEW_CAP
            lane_counts.append(prompt)
        if lane_counts != count_rows[group_id]:
            raise ValueError("Original audited token counts differ")
        diff = differences(old, value)
        expected_diff = [{"path": "/0/requests/"+str(i)+"/max_tokens", "before": OLD_CAP, "after": NEW_CAP} for i in range(g["concurrency"])]
        if diff != expected_diff:
            raise ValueError("Only outer request output-cap changes are permitted")
        outputs[filename] = encode(value)
        changes.append({"file": filename, "source_sha256": source_files[filename], "output_sha256": sha(outputs[filename]), "changes": diff})
        result_groups.append(g)
        counts.append({"id": group_id, "prompt_tokens": lane_counts})
    outputs["all-prepared.json"] = encode(result_groups)
    result = {"groups": len(result_groups), "requests": sum(len(g["requests"]) for g in result_groups), "cap": NEW_CAP,
              "prepared_sha256": {name: sha(data) for name, data in outputs.items()},
              "source_sha256": copy.deepcopy(audit["source_sha256"]), "tokenizer_sha256": copy.deepcopy(audit["tokenizer_sha256"]),
              "counts": counts, "selected_groups": selected,
              "parent_audit": {"sha256": parent_sha, "cap": audit["cap"], "groups": audit["groups"], "requests": audit["requests"]},
              "original_prepared_sha256": copy.deepcopy(source_files), "source_lock_sha256": lock_sha,
              "selection_sha256": selection_sha, "selection_file": "selection.json",
              "outer_cap_override": {"from": OLD_CAP, "to": NEW_CAP, "task_metadata_unchanged": True},
              "exact_structural_diff": changes, "builder_sha256": sha(Path(__file__).read_bytes()),
              "scope": "Supplemental matched output-budget condition only. Original4096 failures remain. Selection is explicit; no inference or implicit retry. Same prepared files must be used on both configurations."}
    # All input/schema/diff checks finish before any output mutation.
    output.mkdir(parents=True, exist_ok=False)
    for name, data in outputs.items():
        (output / name).write_bytes(data)
    (output / "selection.json").write_bytes(selection_bytes)
    (output / "prepared-audit.json").write_bytes(encode(result))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prepared", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--parent-audit-sha256", required=True)
    p.add_argument("--source-lock", required=True, type=Path)
    p.add_argument("--source-lock-sha256", required=True)
    p.add_argument("--selection", required=True, type=Path)
    p.add_argument("--selection-sha256", required=True)
    args = p.parse_args()
    try:
        result = build(args.prepared, args.output, args.parent_audit_sha256, args.source_lock, args.source_lock_sha256, args.selection, args.selection_sha256)
    except (OSError, ValueError, KeyError, TypeError) as error:
        p.exit(2, type(error).__name__ + ": " + str(error) + "\n")
    print(json.dumps({"groups": result["groups"], "requests": result["requests"], "cap": result["cap"], "selected_groups": result["selected_groups"]}))


if __name__ == "__main__":
    main()
