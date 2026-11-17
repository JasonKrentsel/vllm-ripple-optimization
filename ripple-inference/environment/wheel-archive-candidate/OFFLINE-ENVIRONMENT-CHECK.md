# Fresh offline environment check

`verify_environment_v001.py` is a standard-library-only verifier for the original 199 distributions. SHA-256: `a581303106cd40c28c877fc6a47941d2666076a3b27bdc36f62e9a3be1fe67ba`. It does not import Torch or other installed packages, initialize CUDA, install packages or mutate the virtualenv. Five CPU tests pass.

The helper requires the exact original provenance SHA-256, an absolute expected virtualenv prefix and a new report path. It refuses the base interpreter, another virtualenv, or metadata located outside the specified prefix. It checks exact Python micro-version, canonical package names, exact versions, duplicate/missing/extra distributions, count 199, and WHEEL/METADATA hashes using the original `Distribution.read_text(...).encode()` semantics. It records raw and text metadata hashes. Vendored nested `.dist-info` files are excluded from the primary metadata lookup. Missing or ambiguous primary metadata entries fail.

`RECORD` and `direct_url.json` text hashes are recorded but not required to equal the original: installers rewrite entry-point paths, bytecode records and direct URLs when restoring a local wheel. This does not replace full wheel archive verification. The output explicitly limits the claim to package/version/metadata integrity; it does not validate native code loading, JIT kernels, model files or serving.

## Refuse reused paths before installing

The primary agent should substitute actual paths below and save the preflight JSON. Run each step only after the prior command succeeds. These are proposed commands, not a completed restore. `NEWENV` and `UV_CACHE_DIR` must be **new nonexistent** paths, with no symlink or existing environment reuse. Both must remain under the intended workspace, separate from the original live environment and artifact store. Do not delete an existing path to make this check pass; choose a fresh numbered attempt.

```bash
set -eu
ARCHIVE=/workspace/ripple-artifact-archive/vllm-2deea9af
NEWENV=/workspace/venvs/vllm-offline-archive-check-001
export UV_CACHE_DIR=/workspace/ripple-offline-cache-check-001
export UV_OFFLINE=1
export UV_PYTHON_DOWNLOADS=never
export PYTHONNOUSERSITE=1
export ARCHIVE NEWENV
PYTHON=/usr/bin/python3.12
UV=/path/to/pinned/uv-0.13.4

"$PYTHON" - <<'PY'
import json, os
from pathlib import Path
workspace = Path('/workspace').resolve(strict=True)
paths = {name: Path(os.environ[name]) for name in ('NEWENV', 'UV_CACHE_DIR')}
for name, path in paths.items():
    if not path.is_absolute() or path.exists() or path.is_symlink():
        raise SystemExit(f'Refusing existing/nonabsolute/symlink path: {name}')
    resolved = path.resolve()
    if not resolved.is_relative_to(workspace) or resolved == workspace:
        raise SystemExit(f'Path outside intended workspace: {name}')
archive = Path(os.environ['ARCHIVE']).resolve(strict=True)
resolved = [path.resolve() for path in paths.values()]
if any(a.is_relative_to(b) or b.is_relative_to(a) for a, b in [(resolved[0], resolved[1]), (resolved[0], archive), (resolved[1], archive)]):
    raise SystemExit('Refusing overlapping environment/cache/archive paths')
report = {'paths_absent_before_restore': {name: str(path.resolve()) for name, path in paths.items()},
          'UV_OFFLINE': os.environ['UV_OFFLINE'], 'UV_PYTHON_DOWNLOADS': os.environ['UV_PYTHON_DOWNLOADS'],
          'network_namespace_isolation': False,
          'network_namespace_note': 'Primary preflight unshare --net failed Operation not permitted; no OS network isolation claim'}
with (archive / 'offline-preflight-001.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
PY
"$UV" --version
"$UV" venv --python "$PYTHON" "$NEWENV"
"$UV" pip sync --python "$NEWENV/bin/python" --offline --no-index \
  --find-links "$ARCHIVE/wheels" --require-hashes "$ARCHIVE/offline.requirements.lock"
"$UV" pip check --python "$NEWENV/bin/python"
"$NEWENV/bin/python" -I -B "$ARCHIVE/verify_environment_v001.py" \
  --provenance "$ARCHIVE/original-provenance.json" \
  --provenance-sha256 0006483c744fb648bb2a43cca11d9c943d160733516ff9fe4463673b1b7df071 \
  --expected-prefix "$NEWENV" --expected-count 199 \
  --output "$ARCHIVE/offline-environment-check-001.json"
```

`uv pip check` must exit zero as well as the verifier. Retain both outputs/exit codes and full install logs. The `-I` interpreter option reduces inherited Python path influence, but this remains an ordinary virtualenv startup. The package check does not execute model code. On this pod, the primary agent reported `unshare --net true` denied with `Operation not permitted`; the supported claim is restoration under uv offline mode, `--no-index`, a new initially absent cache and local hashed wheels. Do not claim network-namespace isolation.

## Bootstrap artifact record

Separately record `uv --version`, the resolved uv path, original uv binary SHA-256, size and platform, then copy that exact binary into a new bootstrap archive path and compare the original/copy hashes. Record the copy's location and hash in the archive manifest. The required version is 0.13.4; a version string alone is weaker than a binary hash. Preserve executable permissions for the eventual Linux restore. The verifier source/hash and original provenance file/hash belong in the same manifest.

Record the Python executable's original/resolved paths and hashes plus `sys.version`, `sys.prefix` and `sys.base_prefix`. Copying a Python executable alone does not archive its shared libraries or standard library. Preserve the exact container image layers and userspace/toolchain separately, and describe host GPU/driver compatibility as external. The archive script never promises indefinite availability of those resources.
