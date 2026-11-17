"""Standard-library-only source verification shared by parent and workers."""

import hashlib
import importlib.util
import json
from pathlib import Path


def verify_sources(root=None, manifest=None):
    """Require byte-identical audited upstream files, without importing torch."""
    if manifest is None:
        manifest = json.loads(
            Path(__file__).with_name("source-pins.json").read_text("utf-8")
        )
    if root is None:
        spec = importlib.util.find_spec("vllm")
        if spec is None or spec.origin is None:
            raise RuntimeError("Pinned vLLM package is not importable")
        root = Path(spec.origin).resolve().parent
    root = Path(root).resolve()
    checked = {}
    for relative, expected in manifest["files"].items():
        path = root / relative
        if not path.is_file():
            raise RuntimeError(f"Missing audited source: {relative}")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f"Audited source hash mismatch: {relative}")
        checked[relative] = actual
    return {"upstream_commit": manifest["upstream_commit"], "files": checked}
