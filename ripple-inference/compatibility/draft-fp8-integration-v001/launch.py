"""Opt-in launcher; preserves installed vLLM files and inherited secret env."""

import argparse
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import runpy
import sys


def prepare(plugin_root):
    plugin_root = Path(plugin_root).resolve()
    sys.path.insert(0, str(plugin_root))
    previous = os.environ.get("PYTHONPATH", "")
    suffix = os.pathsep + previous if previous else ""
    os.environ["PYTHONPATH"] = str(plugin_root) + suffix
    importlib.invalidate_caches()
    entries = [e for e in importlib.metadata.entry_points(group="vllm.general_plugins")
               if e.name == "ripple_fp8_kv_v001"]
    if len(entries) != 1 or entries[0].value != "ripple_fp8_kv:register":
        raise RuntimeError("Expected exactly one isolated experiment entry point")
    from ripple_fp8_kv.pins import verify_sources

    return verify_sources()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reports-dir", type=Path)
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("vllm_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    pins = prepare(Path(__file__).resolve().parent / "plugin")
    if args.preflight_only:
        print(json.dumps({"source_pins_passed": True, "files": len(pins["files"]),
                          "torch_imported": "torch" in sys.modules}))
        return
    command = args.vllm_args
    if command[:1] == ["--"]:
        command = command[1:]
    if not command or command[0] != "serve" or args.reports_dir is None:
        parser.error("requires --reports-dir NEW_DIR -- serve <unchanged arguments>")
    report_dir = args.reports_dir.resolve()
    report_dir.mkdir(parents=True, exist_ok=False)
    os.environ["RIPPLE_FP8_KV_REPORT_DIR"] = str(report_dir)
    os.environ["RIPPLE_FP8_KV_OPT_IN"] = "v001"
    allowed = os.environ.get("VLLM_PLUGINS")
    # An unset allowlist already discovers this package; preserve other plugins.
    if allowed is not None:
        names = [name for name in allowed.split(",") if name]
        if "ripple_fp8_kv_v001" not in names:
            names.append("ripple_fp8_kv_v001")
        os.environ["VLLM_PLUGINS"] = ",".join(names)
    # Explicit registration makes parent failures fatal. Child processes repeat
    # registration through the normal general-plugin discovery path.
    from ripple_fp8_kv import register

    register()
    sys.argv = ["vllm", *command]
    runpy.run_module("vllm.entrypoints.cli.main", run_name="__main__")


if __name__ == "__main__":
    main()
