"""Read-only source/worker lock verification before CPU preparation or inference."""
import argparse
import hashlib
import json
from pathlib import Path


def verify(root, expected_lock_sha256):
    root = Path(root).resolve()
    lock_path = root / "context-matrix-v001/source-lock.json"
    digest = hashlib.sha256(lock_path.read_bytes()).hexdigest()
    if digest != expected_lock_sha256:
        raise ValueError("Supplemental source lock hash differs")
    lock = json.loads(lock_path.read_bytes())
    if lock["files"].get("bench-v3-r3-while/tool_worker.py") != "fba76a2b81dd420d5317861be69c8d966f787f5891520e3b46213a4b894cf22c":
        raise ValueError("Versioned evaluator identity differs")
    for relative, expected in lock["files"].items():
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Source/dependency mismatch: " + relative)
    return {"pass": True, "source_lock_sha256": digest, "checked_files": len(lock["files"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--expected-lock-sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.root, args.expected_lock_sha256)))


if __name__ == "__main__":
    main()
