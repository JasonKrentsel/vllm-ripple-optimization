# Archive verifier v002

Use `wheel_archive_v002.py` for the remaining archive work. The original `wheel_archive.py` is preserved unchanged (SHA-256 `b123a6c636950712f1b919fb4da079a90ff911ddabec3705baba0d7e450dac39`). v002 SHA-256 is `d5c35f99998b871aaeb401109d550afc85f45cdd5dbc537a78230148e4667f4c`.

The original environment recorder calls `dist.read_text(filename)` and hashes `content.encode()`. That reads metadata as UTF-8 text with universal newline conversion. Thus its WHEEL/METADATA hashes are **text hashes**, not necessarily hashes of raw installed bytes. v001 incorrectly treated them as raw bytes.

The primary agent traced the interegular stop to this distinction. It reported identical installed and wheel METADATA raw SHA-256 `c7598668f970b37c6d21612cc2abc9253156bf8b5c3905524793ed9af309acb3`; CRLF-to-LF text SHA-256 `ed9049b0decb4c54cfc886aecc9f09a2ad9fbbbdf93fb649fbf1543560abffa7` matches the catalog. This local subagent did not independently read the remote file.

v002 first checks the **unchanged full wheel archive SHA-256** and its membership in the original lock. It then decodes each metadata member using UTF-8, strict errors and `newline=None`, re-encodes that text to UTF-8, and requires the resulting text hash to equal the original recorded hash. It does not strip spaces, parse/reformat fields, ignore content differences or accept a raw-hash match instead of the required text hash.

For each WHEEL/METADATA member, the output records `raw_sha256`, `text_sha256`, `expected_installed_text_sha256`, `match_mode: utf8_universal_newlines_text_sha256`, `raw_sha256_also_matches_expected` and `newline_normalization_changed_bytes`. The manifest records verifier version/script hash and that original provenance did not record raw installed metadata hashes. `metadata_matches_installed` means the original installed **text-hash semantics** matched; it is not a new claim that raw installed bytes were read by this script.

The six CPU tests in `test_wheel_archive_v002.py` use the actual `importlib.metadata.PathDistribution.read_text` API as the oracle. CRLF-only variation passes, while actual metadata changes, whitespace changes and full-archive corruption fail. LF and bare CR handling match the original recorder. All six pass. An initial attempt used a sandbox-inaccessible Windows temporary directory; tests now use an owned temporary directory beside the test file.

To inspect an already complete `.part` file without renaming or downloading it, the primary agent can run:

```python
import json
from pathlib import Path
from wheel_archive_v002 import verify_wheel
catalog = json.loads(Path("selected-wheels.json").read_text())
row = next(item for item in catalog["packages"] if item["name"] == "interegular")
part = Path("wheels") / (row["selected"]["filename"] + ".part")
print(json.dumps(verify_wheel(part, row), indent=2))
```

Only after this succeeds should the primary explicitly rename the verified file and resume `fetch` using v002. Existing completed wheels are verified again; the helper does not overwrite them. Keep v001, its failure log, this change note and the final v002 manifest for provenance. A complete wheel archive and clean offline restore are still separate validation stages.
