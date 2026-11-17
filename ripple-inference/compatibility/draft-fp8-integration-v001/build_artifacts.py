"""Rebuild source pins and an additive patch using read-only Git operations."""

import argparse
import difflib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile

COMMIT = "2deea9af98f5d26334fa98cde44df2db4a09ba72"
SOURCES = (
    "plugins/__init__.py",
    "model_executor/models/ricursive_dflash2.py",
    "model_executor/models/qwen3_dflash.py",
    "model_executor/models/qwen3_dflash2.py",
    "model_executor/model_loader/utils.py",
    "model_executor/model_loader/weight_utils.py",
    "model_executor/layers/linear.py",
    "model_executor/layers/quantization/online/fp8.py",
    "model_executor/layers/quantization/input_quant_fp8.py",
    "model_executor/layers/fusion/quant_activation.py",
    "model_executor/kernels/linear/scaled_mm/ScaledMMLinearKernel.py",
    "model_executor/kernels/linear/scaled_mm/cutlass.py",
    "v1/worker/gpu/spec_decode/dflash/utils.py",
    "v1/worker/gpu/spec_decode/dflash/speculator.py",
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-repo", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    pins = {"upstream_commit": COMMIT, "files": {}}
    for name in SOURCES:
        blob = subprocess.run(
            ["git", "-C", str(args.source_repo), "show", f"{COMMIT}:vllm/{name}"],
            check=True, capture_output=True,
        ).stdout
        pins["files"][name] = hashlib.sha256(blob).hexdigest()
    path = root / "plugin/ripple_fp8_kv/source-pins.json"
    path.write_text(json.dumps(pins, indent=2) + "\n", encoding="utf-8", newline="\n")

    files = [root / "launch.py"]
    files.extend(p for p in (root / "plugin").rglob("*")
                 if p.is_file() and "__pycache__" not in p.parts)
    files = sorted(files)
    manifest = {"candidate": "draft-fp8-integration-v001", "runtime_files": {}}
    patch = []
    archive_buffer = io.BytesIO()
    archive = tarfile.open(
        fileobj=archive_buffer, mode="w", format=tarfile.USTAR_FORMAT
    )
    for path in files:
        relative = path.relative_to(root).as_posix()
        data = path.read_bytes()
        if b"\r" in data:
            raise RuntimeError(f"Runtime artifact requires canonical LF: {relative}")
        manifest["runtime_files"][relative] = {
            "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)
        }
        member = tarfile.TarInfo("draft-fp8-kv-v001/" + relative)
        member.size = len(data)
        member.mode = 0o644
        member.mtime = 0
        archive.addfile(member, io.BytesIO(data))
        destination = "ripple-inference/plugins/draft-fp8-kv-v001/" + relative
        patch.extend(difflib.unified_diff(
            [], data.decode("utf-8").splitlines(keepends=True),
            fromfile="/dev/null", tofile="b/" + destination,
        ))
    archive.close()
    archive_bytes = archive_buffer.getvalue()
    (root / "deployment.tar").write_bytes(archive_bytes)
    manifest["deployment_tar_sha256"] = hashlib.sha256(archive_bytes).hexdigest()
    (root / "candidate.patch").write_text(
        "".join(patch), encoding="utf-8", newline="\n"
    )
    (root / "runtime-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps({"files": len(files), "source_pins": len(SOURCES),
                      "tar_sha256": manifest["deployment_tar_sha256"],
                      "patch_sha256": hashlib.sha256(
                          (root / "candidate.patch").read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
