# Runtime input snapshot closure

The old input archives preserve their listed bytes correctly, but omit README files that the frozen benchmark source preflight requires. This is a collector omission, not a reason to weaken the benchmark hashes or rewrite a historical archive.

| Archive epoch audited | Required missing members |
|---|---|
| 016 initial | `matrix-plan-002/README.md`, `matrix-plan-003/README.md` |
| 016 replay001 | Both matrix READMEs and `heldout-long-quality-v001/README.md` |
| 019 initial | Both matrix READMEs and held-out README |
| 019 operations001 | Both matrix READMEs and held-out README |

The read-only audit verified each TAR against its outer manifest, including every listed entry's exact size and SHA256, before inspecting nested dependencies. All four outer archive checks passed. Runtime source references already included in the archives matched their hashes; the three README paths above were the omissions. See `archive-audit.json` for per-archive detail and hashes.

## Collector change

The collector now explicitly closes the three source locks used by actual runtime preflights: matrix plans 002 and 003 (`source_hashes_by_deployed_relative_path` and `package_file_sha256`) and held-out quality (`root_source_sha256` and `package_sha256`). If a package is deployed, its lock and every referenced file must exist and match its recorded hash before snapshot output is created. Referenced files are included regardless of extension. Paths must be canonical, contained within the deployment root, and regular files. Snapshot serialization rechecks the required hashes to detect changes during collection. The new manifest records which runtime locks were checked.

This retains the root-A collector's `profile-tools/*.json` inclusion. It does not change a frozen harness, existing archive, model manifest, server configuration, or dependency lock. Future runs must use a new immutable snapshot; an existing run can add a complete named revision via the existing `--snapshot-label` option. A new label is an additional input epoch, not a retroactive claim about the original epoch.

Other nested manifests enumerate historical analysis reports, vendor source references, or documentation that the deployed runtime does not verify. Examples include cache-control source-research snapshots, resume-analysis reports, and SGLang vendor requirements. The audit records those omissions as **provenance-only**, not active runtime failures. This patch deliberately does not require undeployed analysis reports to start a server. The original source repository and referenced external artifacts are still needed for a full historical research reconstruction; the input TAR is not a universal archive of every citation or model/environment dependency.

## Validation performed

Six CLI tests passed against the actual collector: manifest-only README inclusion, inclusion of a referenced non-glob CSV, exact LF and CRLF preservation, all archived-file hashes, refusal to overwrite an existing snapshot, missing README, mismatched README, missing lock in a deployed package, invalid hash, and traversal rejection. Several checks are grouped in one test. Python syntax was checked against the 3.12 grammar.

The stronger roundtrip used the real 019 operations001 archive:

1. Restore the hash-verified archive to a fresh temporary root.
2. Add only the three absent README files from the local repository after verifying their raw bytes against the hashes already stored in the historical nested manifests.
3. Install the candidate collector in this temporary fixture and produce a new complete snapshot.
4. Materialize that snapshot into a second fresh root, again validating all bytes.
5. Execute the frozen source entry points `cache-control-v001.verify_package` for plan 002, `cache-control-v002.verify_package` for plan 003, and `heldout.dependencies`.

All three source preflights passed. The original TAR hash stayed unchanged. No tokenizer was loaded, HTTP request sent, GPU accessed, or inference run. `restored-preflight.json` records the exact helper hashes and overlay files. Its all-zero source commit is explicitly a temporary CPU fixture marker; it is not production provenance. Temporary roots and test archives were removed after validation, and their former paths in the report are evidence identifiers rather than retained rebuild assets.

## Historical rebuild procedure

Prefer a **complete named snapshot revision** that includes these runtime files and matches the benchmark input epoch. Restore it with the existing `materialize_run_inputs.py` into a new root, then reconstruct the separately pinned environment and model artifacts. Source-package verification comes before timed or networked benchmark execution.

When rebuilding an older incomplete epoch, preserve its original TAR and manifest. Restore those bytes first. Supply an explicit separately recorded supplement containing only absent files whose bytes match the expected hashes below; never replace an already restored file or edit an expected hash to make it pass. The exact files are present in this repository and the original staged packages:

| Missing path | Bytes | Expected SHA256 |
|---|---:|---|
| `matrix-plan-002/README.md` | 10857 | `63c672537339194e6472bd68d64af89e0871a6b7465f614e54dfd09e8d66bc16` |
| `matrix-plan-003/README.md` | 4927 | `cb629c16ce299a2bbf781b78f112e2fa800204608c0b119c88b1c277071a19aa` |
| `heldout-long-quality-v001/README.md` | 5644 | `929446f74f373d380c766fc73096e8d4a575c97028d766b14dc15f6cf774595b` |

An overlay manifest must record its archive SHA256 and each canonical path, byte count, and file SHA256, plus the original input-manifest identity. Verify the archive and every entry, reject links/traversal/duplicates/unlisted members, and create absent files exclusively. The existing v1 materializer does **not** consume additive archives automatically; do not pass a supplement to it as if it were a complete snapshot. The parent reports pod B recorded a separate README supplement without changing the original TAR. Preserve that supplement's own evidence when using that rebuild path.

After restoring the exact missing files, run the same frozen source preflights and record success before inference. With the corrected collector installed, create a new complete named revision and record its actual source commit and input epoch. Keep both the historical original and its supplement so the repair remains visible. Do not infer that a Git checkout's line endings match the deployed bytes: match the existing SHA256 first, and fail if no exact source is available.

Reproduction helpers in this directory accept explicit paths. Use the repository's uv-managed Python. `audit_archives.py` is read-only; `preflight_restored.py` writes only new temporary roots beneath its own directory, uses exact raw repository bytes, and calls source-verification functions only. No model downloads or environment installation are part of these helpers.
