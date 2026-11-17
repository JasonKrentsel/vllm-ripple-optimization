"""Verify archived bytes, then audit active runtime and provenance manifests."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import sys

sys.dont_write_bytecode = True


def load_module(path):
    spec = importlib.util.spec_from_file_location("snapshot_materializer", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def audit(materializer, manifest):
    payloads, verified = materializer.verify(manifest)
    files = dict(payloads)
    checks = []
    for name, content in payloads:
        if PurePosixPath(name).name not in (
                "source-manifest.json", "source-lock.json", "package-manifest.json"):
            continue
        data = json.loads(content)
        groups = []
        for field in ("source_hashes_by_deployed_relative_path", "root_source_sha256"):
            if field in data:
                groups.append((field, "", data[field]))
        parent = str(PurePosixPath(name).parent)
        for field in ("package_file_sha256", "package_sha256", "sha256"):
            if isinstance(data.get(field), dict):
                groups.append((field, parent, data[field]))
        if isinstance(data.get("vendor_files"), list):
            groups.append(("vendor_files", parent,
                           {item["file"]: item["sha256"]
                            for item in data["vendor_files"]}))
        runtime = name in (
            "matrix-plan-002/source-manifest.json",
            "matrix-plan-003/source-manifest.json",
            "heldout-long-quality-v001/source-lock.json")
        for field, prefix, mapping in groups:
            missing, mismatched = [], []
            for relative, expected in mapping.items():
                # Some archived provenance-only manifests use Windows separators.
                full = str(PurePosixPath(prefix) / relative.replace("\\", "/"))
                if full not in files:
                    missing.append({"path": full, "expected_sha256": expected})
                elif hashlib.sha256(files[full]).hexdigest() != expected:
                    mismatched.append(full)
            checks.append({"manifest": name, "field": field,
                           "active_runtime_gate": runtime, "references": len(mapping),
                           "missing": missing, "mismatched": mismatched,
                           "pass": not missing and not mismatched})
    return {"input_manifest": str(manifest), "archive_verification": verified,
            "active_runtime_closure_pass": all(
                item["pass"] for item in checks if item["active_runtime_gate"]),
            "checks": checks}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--materializer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("manifests", type=Path, nargs="+")
    args = parser.parse_args()
    module = load_module(args.materializer)
    result = {"materializer_sha256": hashlib.sha256(
        args.materializer.read_bytes()).hexdigest(),
        "scope": "Read-only nested manifest audit; no extraction or inference",
        "archives": [audit(module, path) for path in args.manifests]}
    args.output.write_text(json.dumps(result, indent=2) + "\n",
                           encoding="utf-8", newline="\n")
    for item in result["archives"]:
        print(json.dumps({"manifest": item["input_manifest"],
                          "runtime_closure_pass": item["active_runtime_closure_pass"],
                          "missing": [missing["path"] for check in item["checks"]
                                      if check["active_runtime_gate"]
                                      for missing in check["missing"]]}))


if __name__ == "__main__":
    main()
