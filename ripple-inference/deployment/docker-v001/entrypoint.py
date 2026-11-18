"""Restore the default pinned checkpoints on first use, then exec vLLM."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


MODELS = Path("/workspace/models")
MANIFEST = Path("/workspace/ripple-opt/models.lock.json")
RESTORE_MODELS = "/opt/ripple/portable/vendor/restore_models.py"
VLLM = "/workspace/ripple-opt/venvs/vllm-offline-check-001/bin/vllm"


def restore_missing_models(args):
    if not args or args[0] != "serve" or "-h" in args or "--help" in args:
        return

    selected = []
    for model in json.loads(MANIFEST.read_text(encoding="utf-8")):
        path = str(MODELS / model["repo"])
        if any(arg in (path, f"--model={path}") or json.dumps(path) in arg for arg in args[1:]):
            selected.append(model)
    if not selected:
        return

    import fcntl

    MODELS.mkdir(parents=True, exist_ok=True)
    with (MODELS / ".ripple-owner.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        missing = []
        for model in selected:
            root = MODELS / model["repo"]
            files = [(root / record["path"], record["size"]) for record in model["files"]]
            if any(not path.is_file() or path.stat().st_size != size for path, size in files):
                missing.append(model)
        if not missing:
            return

        print("Restoring pinned models: " + ", ".join(model["repo"] for model in missing), flush=True)
        with tempfile.TemporaryDirectory() as temporary:
            manifest = Path(temporary) / "models.lock.json"
            manifest.write_text(json.dumps(missing), encoding="utf-8")
            subprocess.run(
                [
                    sys.executable, "-I", "-B", RESTORE_MODELS,
                    "--manifest", str(manifest), "--models-root", str(MODELS),
                ],
                check=True,
            )


if __name__ == "__main__":
    args = sys.argv[1:]
    restore_missing_models(args)
    os.execv(VLLM, [VLLM, *args])
