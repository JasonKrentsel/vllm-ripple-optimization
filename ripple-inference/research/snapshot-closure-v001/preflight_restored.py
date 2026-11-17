"""Restore, add hash-matched missing docs, recollect, and run source preflights.

Only frozen Python source verification functions execute. No model/tokenizer,
credentials, HTTP client, server lifecycle action, or inference is invoked.
"""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--materializer", type=Path, required=True)
    parser.add_argument("--repository-inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    materializer = load_module("materializer", args.materializer)
    audit = load_module("closure_audit", HERE / "audit_archives.py")
    inputs = args.repository_inputs.resolve()
    collector = inputs / "scripts/hash_run_inputs.py"
    manifest = json.loads(args.manifest.read_text())
    archive = args.manifest.parent / manifest["source_snapshot"]["path"]
    original_sha = sha(archive)
    overlays = []
    with tempfile.TemporaryDirectory(dir=HERE) as temporary:
        restored = Path(temporary) / "historical"
        initial_report = materializer.materialize(args.manifest, restored)
        for package, filename, field in (
                ("matrix-plan-002", "source-manifest.json", "package_file_sha256"),
                ("matrix-plan-003", "source-manifest.json", "package_file_sha256"),
                ("heldout-long-quality-v001", "source-lock.json", "package_sha256")):
            lock_path = restored / package / filename
            if not lock_path.exists():
                continue
            lock = json.loads(lock_path.read_text())
            for relative, expected in lock[field].items():
                path = restored / package / relative
                if path.exists():
                    continue
                source = inputs / package / relative
                if sha(source) != expected:
                    raise ValueError("No byte-exact source for overlay: " + str(source))
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream:
                    stream.write(source.read_bytes())
                overlays.append({"path": package + "/" + relative,
                                 "source": str(source), "sha256": expected,
                                 "bytes": path.stat().st_size})
        # This is a temporary CPU fixture, never a production run provenance.
        (restored / "hash_run_inputs.py").write_bytes(collector.read_bytes())
        run = restored / "runs" / manifest["run_id"]
        run.mkdir(parents=True)
        command = [sys.executable, "-B", str(restored / "hash_run_inputs.py"),
                   "--root", str(restored), "--run-id", manifest["run_id"],
                   "--source-commit", "0" * 40, "--snapshot-label", "cpu-closure-test"]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode:
            raise RuntimeError(result.stderr)
        fresh_manifest = run / "inputs-manifest.cpu-closure-test.json"
        closure = audit.audit(materializer, fresh_manifest)
        if not closure["active_runtime_closure_pass"]:
            raise RuntimeError("New snapshot remains incomplete")
        fresh = Path(temporary) / "fresh-roundtrip"
        fresh_report = materializer.materialize(fresh_manifest, fresh)
        source_checks = []
        for version, plan in (("v001", "matrix-plan-002"),
                              ("v002", "matrix-plan-003")):
            helper_path = fresh / ("cache-control-" + version) / "run_cold_stage.py"
            if not helper_path.exists() or not (fresh / plan).exists():
                continue
            helper = load_module("cache_control_" + version, helper_path)
            helper.verify_package(fresh, fresh / plan)
            source_checks.append({"entry": version + ".verify_package(" + plan + ")",
                                  "helper_sha256": sha(helper_path), "pass": True})
        heldout_path = fresh / "heldout-long-quality-v001/heldout.py"
        if heldout_path.exists():
            heldout = load_module("heldout_source_preflight", heldout_path)
            heldout.dependencies(fresh)
            source_checks.append({"entry": "heldout.dependencies(restored_root)",
                                  "helper_sha256": sha(heldout_path), "pass": True})
        report = {"pass": True, "original_archive_unmodified": sha(archive) == original_sha,
                  "original_archive": initial_report,
                  "overlay_files": overlays, "collector_sha256": sha(collector),
                  "fresh_snapshot": fresh_report,
                  "fresh_runtime_closure_pass": closure["active_runtime_closure_pass"],
                  "source_preflights": source_checks,
                  "scope": "Source-package gates only; no tokenizer, HTTP or inference",
                  "fixture_source_commit": "0" * 40,
                  "fixture_source_commit_meaning": "CPU fixture placeholder, not production provenance"}
    args.output.write_text(json.dumps(report, indent=2) + "\n",
                           encoding="utf-8", newline="\n")
    print(json.dumps({key: report[key] for key in (
        "pass", "original_archive_unmodified", "fresh_runtime_closure_pass",
        "source_preflights")}))


if __name__ == "__main__":
    main()
