# Exact wheel archive and offline restore plan

Status: 199 pinned distributions have one metadata-selected Linux x86_64 / CPython 3.12-compatible wheel URL and an archive SHA-256 authorized by the existing lock. **No production wheels were downloaded, no offline restoration was run, and no serving environment was changed by this audit.** CPython 3.12 also uses compatible `abi3` and pure-Python wheels; not every filename should say `cp312`.

The machine-readable catalog is [selected-wheels.json](wheel-archive-candidate/selected-wheels.json), with original allowed hashes, exact selected URL/hash, index provenance, index-response hash, installed metadata hashes, and tags for every package. Its input lock SHA-256 is `c2e6d7563f88da1e7663c7fcdac47645ace9d71b44b358bd98e550054a6b7ab9`; installed provenance SHA-256 is `0006483c744fb648bb2a43cca11d9c943d160733516ff9fe4463673b1b7df071`. The metadata-known download subtotal is 3,127,005,674 bytes, **excluding** torch, torchaudio, torchcodec, torchvision, triton and vLLM; it is not a total size estimate.

## What the earlier rebuild proves

The online fresh environment restored all 199 exact package versions from the hashed lock. The first offline attempt failed because the Triton **dependency wheel** was absent from the uv cache, not because of a compiled Triton kernel cache. It does not prove the existing cache can rebuild offline. Installed `WHEEL_sha256` is the hash of the small `.dist-info/WHEEL` metadata file, not of the wheel ZIP; the catalog separately records archive hashes.

The pinned uv 0.13.4 CLI has no `uv pip download` command: its [`PipCommand` enum](https://github.com/astral-sh/uv/blob/0.13.4/crates/uv-cli/src/lib.rs#L788) exposes compile, sync, install, uninstall, freeze, list, show, tree, check and debug. Use the supplied standard-library downloader, or a separately installed pinned pip download tool. Do not add pip to the serving environment merely to archive dependencies. [pip download](https://pip.pypa.io/en/stable/cli/pip_download/) is an alternative, but must use the original hashes and `--no-deps`, with the correct platform/index inputs.

## Minimal commands for the primary agent

These are proposed Linux commands, not commands executed during this audit. First copy `wheel-archive-candidate/wheel_archive.py` and `selected-wheels.json` to an archive staging directory outside the serving virtualenv. Set the paths to the already pinned uv binary, existing Python 3.12 interpreter and a new directory. Ensure sufficient disk space; the 12 GiB value is a download ceiling, not a storage estimate.

```bash
ARCHIVE=/workspace/ripple-artifact-archive/vllm-2deea9af
PYTHON=/usr/bin/python3.12
UV=/path/to/pinned/uv-0.13.4
mkdir -p "$ARCHIVE/wheels"
"$PYTHON" "$ARCHIVE/wheel_archive.py" fetch \
  --catalog "$ARCHIVE/selected-wheels.json" \
  --wheelhouse "$ARCHIVE/wheels" \
  --output "$ARCHIVE/archived.json" --max-total-bytes 12884901888
"$PYTHON" "$ARCHIVE/wheel_archive.py" verify \
  --catalog "$ARCHIVE/archived.json" \
  --wheelhouse "$ARCHIVE/wheels" --output "$ARCHIVE/reverified.json"
```

Each file is downloaded from its selected URL without dependency resolution. The tool checks the archive SHA-256 against the original lock and compares its WHEEL and METADATA bytes to installed provenance before renaming the partial file. It fails on unresolved selection, ambiguity, mismatched hash/metadata, missing wheel or budget exhaustion. A failed `.part` file is retained for inspection and must be removed explicitly before retrying that file. The fetch command does not write an offline lock until all 199 wheels verify. Its generated `offline.requirements.lock` preserves every version while replacing network direct URLs with local package pins and exactly one verified archive hash each. Keep this derived lock alongside the original lock, catalog, script hash and a Git commit identifier; it is not a new dependency solve.

For torchaudio and torchvision, published manylinux x86_64 filenames coexist with generic `linux_x86_64` installed WHEEL tags. Selection allows that narrow filename retagging while preserving Python/ABI/architecture and requiring the original archive hash. Archive metadata verification remains mandatory. Never select the aarch64 or Windows wheel just because its hash also appears in the original multi-platform lock.

Use a **new empty uv cache and new virtualenv** to establish package restoration independent of the live cache. Confirm the pinned uv binary and Python are already present; disable automatic interpreter downloads. Do not point these commands at the running environment.

```bash
export UV_OFFLINE=1
export UV_PYTHON_DOWNLOADS=never
export UV_CACHE_DIR="$ARCHIVE/offline-check-empty-cache"
NEWENV=/workspace/venvs/vllm-offline-archive-check-001
test ! -e "$NEWENV"
test ! -e "$UV_CACHE_DIR"
"$UV" venv --python "$PYTHON" "$NEWENV"
"$UV" pip sync --python "$NEWENV/bin/python" --offline --no-index \
  --find-links "$ARCHIVE/wheels" --require-hashes \
  "$ARCHIVE/offline.requirements.lock"
"$UV" pip check --python "$NEWENV/bin/python"
"$UV" pip freeze --python "$NEWENV/bin/python" > "$ARCHIVE/offline-freeze.txt"
```

Compare the canonical package-name/version set to all 199 installed provenance entries; the original freeze may record vLLM as a direct URL, while the offline freeze can show a version pin. Also compare installed WHEEL/METADATA hashes again. Save full command output, exit codes, binary hashes, Python/uv versions, empty-cache proof and generated environment provenance. Network isolation strengthens the rehearsal beyond `--offline`; a later cold-cache GPU-serving rehearsal must separately prove that JIT/backends do not fetch missing compiler or kernel artifacts. Package restoration alone proves neither serving correctness nor output speed.

## Preserve more than wheels

Copy the verified archive to durable storage outside this pod and verify hashes at the destination before describing it as preserved. `/workspace` is ephemeral. Record retention/location/access separately from the public URL catalog. Keep original wheel bytes, not only unpacked uv cache directories. Do not assume upstream nightly URLs remain available.

For every historical Git configuration, retain: its commit and source tree, original/derived locks, selected-wheel catalog and wheel bytes, Python and uv binaries or reconstructible exact image layer bytes, OCI manifest plus image layers (a digest alone is not an archive), model and draft snapshot files and hashes including tokenizer/config/custom Python, custom adapter/extension source and hashes, launch environment/PATH, fixtures and measurement code, CUDA userspace/toolchain, driver and firmware inventory, and raw validation evidence. Model files are already on the pod; use their existing model-lock hashes when copying them to durable storage rather than downloading a second model. An archive should map each Git commit to a content-addressed artifact manifest so shared wheels/models are stored once.

The GPU, host driver, container runtime and future compatible operating system remain external dependencies. Even a complete byte archive cannot guarantee indefinite hardware availability or identical performance. Label separately: metadata catalog complete; artifacts archived; clean package restore passed; cold serving restore passed; matched quality/capacity/speed validation passed.
