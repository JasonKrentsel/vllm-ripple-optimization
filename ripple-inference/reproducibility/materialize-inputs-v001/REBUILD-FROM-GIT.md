# Rebuild historical deployed inputs from Git evidence

Use the recorded run's **exact input archive**, not a newly normalized working-tree copy. Git LF normalization can differ from historically deployed CRLF bytes. This helper preserves bytes, verifies the archive SHA256/size and every listed file SHA256/size, and extracts only into a nonexistent directory. It never downloads models, installs dependencies, runs archived code, or launches a GPU process.

**Historical completeness correction:** byte verification of a TAR does not prove closure of the nested runtime source manifests. Run016's `replay001` and run019's original/`operations001` snapshots omit both matrix-plan README files and the held-out README; run016's initial and run015's `matrix003` snapshots omit the two matrix READMEs. These files are required by frozen source preflights. Preserve the original archives and use the bounded repair below before benchmarking. The [closure audit and validated collector fix](../../research/snapshot-closure-v001/README.md) document exact hashes and the successful restored-source roundtrip. New collector snapshots record `runtime_dependency_checks`; inspect those records and their matching input epoch rather than trusting the word "complete" alone.

## Restore sequence

1. Obtain the repository at an immutable evidence commit containing the chosen run's manifest/archive pair **matching the benchmark input epoch**. Use its named revision when applicable, such as `replay001` for run016's replay inputs or `matrix003` for run015's matrix inputs. Retain that evidence checkout separately. Inspect the manifest's `source_git_commit`, `snapshot_label`, `snapshot_kind`, `runtime_dependency_checks` when present, and any erratum: the source commit may precede the commit archiving its results. Verify the recorded commit exists in Git. The manifest/archive hashes govern deployed bytes; do not rewrite expected hashes to match a checkout. Historical pairs listed above also require the exact missing-README repair.

2. Recreate the recorded host/container prerequisites from `hardware.json` and `environment/provenance.json`. The tested image is `runpod/pytorch:2.1.0-cu1320-torch280-ubuntu2404`, boot-log digest `sha256:0e4233027c75e504110202dfd5c5ccc0b315826d9c5cb808738982dffcfda2ec`; use the immutable digest when available. Original host driver595.91.07, SM120 GPU, Ubuntu24.04/x86_64 and Python3.12.3 are recorded. An image tag alone is insufficient, and a container does not reproduce the host driver/GPU.

3. Verify and materialize the primary inputs **before creating the environment**. On a fresh isolated host where `/workspace/ripple-opt` does not exist:

```bash
uv venv --python 3.12.3 /workspace/rebuild-tools/.venv
export RIPPLE_EVIDENCE_INPUTS=/path/to/evidence/ripple-inference
export RIPPLE_INPUT_MANIFEST="$RIPPLE_EVIDENCE_INPUTS/results/candidate-vllm-draft-fp8-matrix-016/inputs-manifest.replay001.json"
export RIPPLE_RESTORE_ROOT=/workspace/ripple-opt
uv run --no-project --python /workspace/rebuild-tools/.venv/bin/python -- python \
  "$RIPPLE_EVIDENCE_INPUTS/reproducibility/materialize-inputs-v001/materialize_run_inputs.py" \
  --manifest "$RIPPLE_INPUT_MANIFEST" \
  --verify-only
uv run --no-project --python /workspace/rebuild-tools/.venv/bin/python -- python \
  "$RIPPLE_EVIDENCE_INPUTS/reproducibility/materialize-inputs-v001/materialize_run_inputs.py" \
  --manifest "$RIPPLE_INPUT_MANIFEST" \
  --destination "$RIPPLE_RESTORE_ROOT"
```

The small rebuild-tools venv is separate from the later inference environment. Replace the evidence checkout path and choose the intended input manifest before running these commands. Run materialization only if verification succeeds. The default archive is `source_snapshot.path` beside the manifest; `--archive` can select another copy, but its recorded SHA256 and size must still match. Do not delete an existing root to satisfy the helper. A different destination is suitable for inspection; recorded absolute launch paths must be recreated in an isolated environment before execution. Do not silently retarget configs and call that a byte-identical historical rebuild.

4. For an affected historical snapshot, perform the hash-checked README repair below. For a new snapshot, confirm the runtime dependency checks and actual members include the files its frozen preflight verifies. The corrected collector can create a **new complete named revision** using `--snapshot-label`, preserving the original pair; that revision records a new input epoch and its actual source commit. The v1 materializer accepts a complete revision directly but does not consume additive TARs or merge into existing roots. The initial server snapshot alone does not bind later benchmarks. Never overlay arbitrary current source files or silently combine snapshots.

5. Restore the exact locked virtualenv at its recorded path using the archived wheels, their hashes and the applicable requirements lock. vLLM source pin is `2deea9af98f5d26334fa98cde44df2db4a09ba72`; SGLang uses its separate0.5.19 lock. Follow `environment/wheel-archive-candidate/OFFLINE-ENVIRONMENT-CHECK.md` and the chosen run's provenance, not an unpinned pip install. Cold014 restored199 distributions and then passed serving checks; that does not replace package/model/host verification on another machine.

6. Restore model/tokenizer bytes at the recorded `/workspace/models/...` paths and verify every entry in the restored `models.lock.json`. Target revision: `b23d6f294102d2266a77f166bd0a35574579810b`; draft: `35609b3be3dd08a822b3ba1257c1ea5dd6f87632`. Large weights, wheel archives, image artifacts and any separately required JIT/toolchain inputs are external to the small source snapshot. Their availability is required; Git alone does not contain the complete deployment.

7. Supply new private API secrets through the documented environment mechanism; secrets are intentionally absent from archives. Use the original guarded launcher/config and separately recorded cold/warm cache policy. Validate startup, required features, simultaneous near128K capacity and measured whole-device memory below70,000,000,000 bytes before performance comparisons. Materialization proves input bytes, not numerical output, speed, or GPU compatibility.

## Bounded historical README repair

Run this immediately after materialization, in a private root with no concurrent writers. It considers only three fixed README paths, requires both their frozen nested-manifest hashes and the known hashes below, preserves already-present matching files, and exclusively creates absent ones. It reads but never modifies the original TAR. The evidence checkout must contain the exact bytes; a normalized or edited copy fails. The JSON repair record is a separate artifact and must not already exist.

```bash
export RIPPLE_REPAIR_RECORD=/workspace/rebuild-tools/inputs-supplement-readmes001.json
uv run --no-project --python /workspace/rebuild-tools/.venv/bin/python -- python -B - <<'PY'
import hashlib, importlib.util, json, os
from pathlib import Path

def sha(data):
    return hashlib.sha256(data).hexdigest()

source = Path(os.environ["RIPPLE_EVIDENCE_INPUTS"]).resolve(strict=True)
root = Path(os.environ["RIPPLE_RESTORE_ROOT"]).resolve(strict=True)
manifest_path = Path(os.environ["RIPPLE_INPUT_MANIFEST"]).resolve(strict=True)
record = Path(os.environ["RIPPLE_REPAIR_RECORD"])
if record.exists():
    raise FileExistsError(record)
manifest_bytes = manifest_path.read_bytes()
manifest = json.loads(manifest_bytes)
archive = manifest_path.parent / manifest["source_snapshot"]["path"]
archive_sha = sha(archive.read_bytes())
if archive_sha != manifest["source_snapshot"]["sha256"]:
    raise ValueError("Original archive hash mismatch")
known = [
    ("matrix-plan-002", "source-manifest.json", "package_file_sha256",
     "63c672537339194e6472bd68d64af89e0871a6b7465f614e54dfd09e8d66bc16"),
    ("matrix-plan-003", "source-manifest.json", "package_file_sha256",
     "cb629c16ce299a2bbf781b78f112e2fa800204608c0b119c88b1c277071a19aa"),
    ("heldout-long-quality-v001", "source-lock.json", "package_sha256",
     "929446f74f373d380c766fc73096e8d4a575c97028d766b14dc15f6cf774595b"),
]
pending, evidence = [], []
for package, lock_name, field, expected in known:
    if not (root / package).exists():
        continue
    target = root / package / "README.md"
    lock = json.loads((root / package / lock_name).read_bytes())
    if lock[field]["README.md"] != expected:
        raise ValueError("Different historical README revision: " + package)
    if target.is_symlink() or not target.resolve().is_relative_to(root):
        raise ValueError("Unsafe README destination")
    exists = target.exists()
    content = target.read_bytes() if exists else (source / package / "README.md").read_bytes()
    if sha(content) != expected:
        raise ValueError("No exact README bytes: " + package)
    evidence.append({"path": package + "/README.md", "bytes": len(content),
                     "sha256": expected, "action": "already-present" if exists else "created"})
    if not exists:
        pending.append((target, content))
for target, content in pending:
    with target.open("xb") as stream:
        stream.write(content)
    if target.read_bytes() != content:
        raise ValueError("Post-write verification failed")
if sha(archive.read_bytes()) != archive_sha:
    raise ValueError("Original archive changed during repair")
with record.open("x", encoding="utf-8") as stream:
    json.dump({"input_manifest_sha256": sha(manifest_bytes),
               "original_archive_sha256": archive_sha, "files": evidence,
               "scope": "Exact absent README supplement; original TAR unchanged"}, stream, indent=2)

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

for version, plan in (("v001", "matrix-plan-002"), ("v002", "matrix-plan-003")):
    helper = root / ("cache-control-" + version) / "run_cold_stage.py"
    if helper.is_file() and (root / plan).is_dir():
        load(version, helper).verify_package(root, root / plan)
heldout = root / "heldout-long-quality-v001/heldout.py"
if heldout.is_file():
    load("heldout_source_check", heldout).dependencies(root)
print("README hashes and frozen source preflights passed; no inference performed.")
PY
```

Keep the repair JSON beside the original evidence when reproducing this epoch. This fixed-path copy does not unpack a supplemental TAR or change expected hashes. Any supplied additive TAR needs its own archive/member verification; the v1 materializer will not apply it. A source preflight failure still blocks benchmarking. On I/O failure, retain and inspect the partial repair rather than deleting or overwriting files. Once repaired, a reviewed collector can record a new complete named revision while leaving the historical pair and repair record intact.

The exact embedded Python snippet was syntax-checked for Python 3.12 and executed locally against a fresh materialization of run016's real `replay001` archive. It created the three missing READMEs and passed both matrix source verifiers and the held-out dependency verifier without HTTP or inference.

## Helper boundaries and evidence

The tool accepts the collector's primary `source_snapshot` schema and ordinary uncompressed TAR/PAX files only. It refuses links, special files, unsupported PAX metadata, traversal/absolute/ambiguous paths, case/Unicode aliases, duplicate/unlisted/missing members, malformed/trailing archives and existing destinations. All content is verified before destination creation and reread after writing. Fixed restrictive output permissions replace archive modes. Run in a private directory without concurrent writers; this is not an isolation boundary against a hostile process with the same filesystem permissions. A failed filesystem write leaves an explicitly reported partial root, which cannot be reused. Defaults bound input archives to128MiB and10,000 files; use explicit limits only after reviewing a larger source manifest. Cryptographic hashes establish integrity relative to a trusted manifest, not publisher identity.

Validation:22 CPU tests ran on Windows/Python3.15;21 passed and1 real-symlink creation test was skipped because the host lacks the privilege. Reparse/symlink-stat rejection passed separately. All8 available unlabelled primary snapshots verified, covering610 file entries. Cold014's105 files were also materialized and reread byte-for-byte into a new local test root. Additionally, run015's matrix003 snapshot passed unchanged helper validation and materialization:146 files, archive SHA256 `10d0b3db313f80a4cf84c00152b3b3fb65c9cbd43ec7e50417ac57c62c0cc9f9`, source commit `a59608ed0c1fe16bb2fb183762cda0388860081f`. That established listed-byte integrity, not runtime closure: the later audit confirmed its two matrix READMEs are missing. Both plans, both cache controllers and both prepared-input directories otherwise appear in the archive. See `TEST-RESULTS-001.json`, `ARCHIVE-VALIDATION-001.json`, `MATRIX003-VALIDATION-001.json`, and the linked closure audit. Older manifests without `source_snapshot` fail closed; use their hash-verified historical Git reconstruction/provenance procedure, including SGLang002's erratum, rather than fabricating a snapshot field.

The helper and tests are standalone standard-library Python. No remote filesystem, environment, running server, root repository or GPU was modified by this task.
