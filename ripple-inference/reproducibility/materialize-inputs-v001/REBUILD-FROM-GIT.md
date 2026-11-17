# Rebuild historical deployed inputs from Git evidence

Use the recorded run's **exact input archive**, not a newly normalized working-tree copy. Git LF normalization can differ from historically deployed CRLF bytes. This helper preserves bytes, verifies the archive SHA256/size and every listed file SHA256/size, and extracts only into a nonexistent directory. It never downloads models, installs dependencies, runs archived code, or launches a GPU process.

## Restore sequence

1. Obtain the repository at an immutable evidence commit containing the chosen run's complete manifest/archive pair **matching the benchmark input epoch**. Prefer a named complete revision, such as `results/<run>/inputs-manifest.matrix003.json` and `inputs-snapshot.matrix003.tar`, for tests run with matrix-plan-003; use the original unlabelled pair for its original epoch. Retain that evidence checkout separately. Inspect the manifest's `source_git_commit`, `snapshot_label`, `snapshot_kind` and any erratum: the source commit may precede the commit archiving its results. Verify the recorded commit exists in Git. The manifest/archive hashes govern deployed bytes; do not rewrite expected hashes to match a checkout.

2. Recreate the recorded host/container prerequisites from `hardware.json` and `environment/provenance.json`. The tested image is `runpod/pytorch:2.1.0-cu1320-torch280-ubuntu2404`, boot-log digest `sha256:0e4233027c75e504110202dfd5c5ccc0b315826d9c5cb808738982dffcfda2ec`; use the immutable digest when available. Original host driver595.91.07, SM120 GPU, Ubuntu24.04/x86_64 and Python3.12.3 are recorded. An image tag alone is insufficient, and a container does not reproduce the host driver/GPU.

3. Verify and materialize the primary inputs **before creating the environment**. On a fresh isolated host where `/workspace/ripple-opt` does not exist:

```bash
python3 /path/to/materialize_run_inputs.py \
  --manifest /path/to/evidence/results/CHOSEN-RUN/inputs-manifest.matrix003.json \
  --verify-only
python3 /path/to/materialize_run_inputs.py \
  --manifest /path/to/evidence/results/CHOSEN-RUN/inputs-manifest.matrix003.json \
  --destination /workspace/ripple-opt
```

Run the second command only if verification succeeds. The default archive is `source_snapshot.path` beside the manifest; `--archive` can select another copy, but its recorded SHA256 and size must still match. Do not delete an existing root to satisfy the helper. A different destination is suitable for inspection; recorded absolute launch paths must be recreated in an isolated environment before execution. Do not silently retarget configs and call that a byte-identical historical rebuild.

4. The collector's `--snapshot-label matrix003` creates a **new complete snapshot**, preserving the original pair. It includes plans002/003, both cache controllers, their prepared files and the actual server configuration/model manifest. The v1 materializer accepts this existing schema directly; no additive merge is required. Confirm the complete revision includes the benchmark/controller files actually used, then materialize that one pair into a fresh root. The initial server snapshot alone does not bind later benchmarks. Do not overlay today's files or silently combine snapshots. Only if a future artifact is genuinely additive would a separate merge-aware tool be needed; v1 intentionally refuses existing destinations.

5. Restore the exact locked virtualenv at its recorded path using the archived wheels, their hashes and the applicable requirements lock. vLLM source pin is `2deea9af98f5d26334fa98cde44df2db4a09ba72`; SGLang uses its separate0.5.19 lock. Follow `environment/wheel-archive-candidate/OFFLINE-ENVIRONMENT-CHECK.md` and the chosen run's provenance, not an unpinned pip install. Cold014 restored199 distributions and then passed serving checks; that does not replace package/model/host verification on another machine.

6. Restore model/tokenizer bytes at the recorded `/workspace/models/...` paths and verify every entry in the restored `models.lock.json`. Target revision: `b23d6f294102d2266a77f166bd0a35574579810b`; draft: `35609b3be3dd08a822b3ba1257c1ea5dd6f87632`. Large weights, wheel archives, image artifacts and any separately required JIT/toolchain inputs are external to the small source snapshot. Their availability is required; Git alone does not contain the complete deployment.

7. Supply new private API secrets through the documented environment mechanism; secrets are intentionally absent from archives. Use the original guarded launcher/config and separately recorded cold/warm cache policy. Validate startup, required features, simultaneous near128K capacity and measured whole-device memory below70,000,000,000 bytes before performance comparisons. Materialization proves input bytes, not numerical output, speed, or GPU compatibility.

## Helper boundaries and evidence

The tool accepts the collector's primary `source_snapshot` schema and ordinary uncompressed TAR/PAX files only. It refuses links, special files, unsupported PAX metadata, traversal/absolute/ambiguous paths, case/Unicode aliases, duplicate/unlisted/missing members, malformed/trailing archives and existing destinations. All content is verified before destination creation and reread after writing. Fixed restrictive output permissions replace archive modes. Run in a private directory without concurrent writers; this is not an isolation boundary against a hostile process with the same filesystem permissions. A failed filesystem write leaves an explicitly reported partial root, which cannot be reused. Defaults bound input archives to128MiB and10,000 files; use explicit limits only after reviewing a larger source manifest. Cryptographic hashes establish integrity relative to a trusted manifest, not publisher identity.

Validation:22 CPU tests ran on Windows/Python3.15;21 passed and1 real-symlink creation test was skipped because the host lacks the privilege. Reparse/symlink-stat rejection passed separately. All8 available unlabelled primary snapshots verified, covering610 file entries. Cold014's105 files were also materialized and reread byte-for-byte into a new local test root. Additionally, run015's named complete matrix003 snapshot passed unchanged helper validation and materialization:146 files, archive SHA256 `10d0b3db313f80a4cf84c00152b3b3fb65c9cbd43ec7e50417ac57c62c0cc9f9`, source commit `a59608ed0c1fe16bb2fb183762cda0388860081f`. Both plans, both cache controllers and both prepared-input directories are present. See `TEST-RESULTS-001.json`, `ARCHIVE-VALIDATION-001.json` and `MATRIX003-VALIDATION-001.json`. Older manifests without `source_snapshot` fail closed; use their hash-verified historical Git reconstruction/provenance procedure, including SGLang002's erratum, rather than fabricating a snapshot field.

The helper and tests are standalone standard-library Python. No remote filesystem, environment, running server, root repository or GPU was modified by this task.
