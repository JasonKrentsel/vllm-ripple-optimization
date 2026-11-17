"""Inspect FlashInfer0.7.4 managed-cache JSON without importing Torch or using a GPU.

Read-only toward the cache. Output must not exist. Preserve the raw cache separately.
The manifest identifies the software/hardware environment, not the model or GPU clocks.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

TILES = (
    "128x32x64B", "128x32x128B", "128x64x64B", "128x64x128B",
    "128x128x64B", "128x128x128B", "256x128x64B", "128x256x64B",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def decode_fields(value):
    if isinstance(value, dict):
        if set(value) == {"__tuple__"}:
            return tuple(decode_fields(x) for x in value["__tuple__"])
        if set(value) == {"__dtype__"}:
            return "torch." + value["__dtype__"]
        raise ValueError("Unknown structural cache-key encoding")
    if isinstance(value, list):
        return [decode_fields(x) for x in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError("Unexpected cache-key field")


def tactic_description(tactic):
    if not isinstance(tactic, int) or isinstance(tactic, bool):
        return {"mapping": "unknown_noninteger_tactic"}
    if tactic == -1:
        return {"tile": "128x128x128B", "swap_ab": False, "scheduler": "DP", "kind": "fallback"}
    if not 0 <= tactic < 32:
        return {"mapping": "outside_pinned_32_tactic_table"}
    return {"tile": TILES[tactic // 4], "swap_ab": tactic % 4 in (0, 2),
            "scheduler": "StreamK" if tactic % 4 >= 2 else "DP", "kind": "tuned_id"}


def inspect(env_dir):
    manifest_path = env_dir / "manifest.json"
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    if manifest.get("cache_schema") != "v2":
        raise ValueError("Expected managed-cache schema v2")
    env_hash = digest(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode())[:16]
    if env_dir.name != env_hash:
        raise ValueError("Environment directory does not match manifest hash; preserve the original directory name")
    files = [{"file": "manifest.json", "sha256": digest(raw), "bytes": len(raw)}]
    rows = []
    total_entries = 0
    for p in sorted((env_dir / "entries").glob("*.json")):
        raw = p.read_bytes()
        entry = json.loads(raw)
        key = entry.get("key")
        if not isinstance(key, str) or p.stem != digest(key.encode())[:24]:
            raise ValueError(f"Entry filename does not match its key: {p.name}")
        files.append({"file": "entries/" + p.name, "sha256": digest(raw), "bytes": len(raw)})
        total_entries += 1
        if entry.get("runner") != "CutlassFp4GemmRunner":
            continue
        fields = decode_fields(entry["key_fields"]) if "key_fields" in entry else None
        row = {"key": key, "file": p.name, "file_sha256": digest(raw),
               "runner": entry["runner"], "tactic": entry.get("tactic"),
               "tactic_description": tactic_description(entry.get("tactic")),
               "profiling_policy": entry.get("profiling_policy"),
               "key_fields_raw": entry.get("key_fields"), "shape_verified": False}
        if fields is not None and len(fields) == 4 and fields[0] == "fp4_gemm" and fields[1] == entry["runner"]:
            shapes = fields[2]
            if len(shapes) >= 2 and len(shapes[0]) == 2 and len(shapes[1]) == 2:
                a, b = shapes[0], shapes[1]
                if a[1] != b[0]:
                    raise ValueError("Packed K dimensions disagree")
                row.update(M=a[0], N=b[1], K=2 * a[1], shape_verified=True)
        rows.append(row)
    coverage = {}
    for row in rows:
        if row["shape_verified"]:
            coverage.setdefault(f"N={row['N']},K={row['K']}", set()).add(row["M"])
    shapes = {k: {"M_buckets": sorted(v), "M8_and_M16_present": {8, 16} <= v} for k, v in coverage.items()}
    return {"gpu_execution": False, "cache_read_only": True, "environment_directory": str(env_dir),
            "environment_hash": env_hash, "manifest": manifest, "total_entry_count": total_entries,
            "cutlass_fp4_entry_count": len(rows), "shapes": shapes, "entries": rows,
            "files": files, "scope": "Stored choices only; does not prove runtime replay, speedup, or baseline-era identity"}


def compare(current, prior):
    old = {entry["key"]: entry for entry in prior["entries"]}
    changes = []
    common = 0
    for row in current["entries"]:
        before = old.get(row["key"])
        if before is None:
            continue
        common += 1
        if before["tactic"] != row["tactic"]:
            changes.append({"key": row["key"], "M": row.get("M"), "N": row.get("N"), "K": row.get("K"),
                            "old_tactic": before["tactic"], "new_tactic": row["tactic"],
                            "old_kernel": before["tactic_description"], "new_kernel": row["tactic_description"]})
    return {"same_environment_manifest": current["manifest"] == prior["manifest"],
            "common_entries": common, "changed_tactics": changes,
            "changed_M8_M16_tactics": [x for x in changes if x["M"] in (8, 16)],
            "speedup_proven": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--env-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--compare", type=Path)
    args = p.parse_args()
    if args.output.exists():
        raise FileExistsError("Refusing to replace an evidence report")
    report = inspect(args.env_dir)
    if args.compare:
        report["comparison"] = compare(report, json.loads(args.compare.read_text(encoding="utf-8")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(report, out, indent=2)
        out.write("\n")
    print(json.dumps({"output": str(args.output), "cutlass_fp4_entries": report["cutlass_fp4_entry_count"],
                      "shapes": report["shapes"], "gpu_execution": False}))


if __name__ == "__main__":
    main()
