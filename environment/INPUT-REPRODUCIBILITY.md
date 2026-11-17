# Historical input-byte reproducibility

**All 332 file entries in the seven available primary run-input manifests can be reconstructed exactly from committed Git blobs.** Of those,298 match raw Git bytes and34 require LF→CRLF conversion. Every reconstructed entry was checked against its recorded SHA256 and byte count. No primary input needed guessed content, replacement hashes, or an uncommitted source file.

This is a source/configuration byte audit and archive validation, not a GPU replay or proof that every external dependency will remain downloadable. The remote server, active006 control, repository files, Git history and original run manifests were not modified by this audit.

The detailed audit is `input-reproducibility-audit.json`, created2026-11-16T23:50:34Z against current Git snapshot `be5e5a163d99e01e7c53c5e0a980187eb56635cf`. Each entry records its manifest hash, mapped repository path, source/current/local hashes, selected immutable commit, Git blob object ID, transformation and reconstructed SHA256. `input-reproducibility-audit-001.json` preserves the earlier audit snapshot.

## Per-run result

| Run | Entries | Raw Git match | Proven LF→CRLF | Authoritative source |
|---|---:|---:|---:|---|
| vLLM003 |30|25|5|`8133aa2bb2586837f0716522a7767d991a68e5cd`|
| vLLM004 |38|33|5|`bf1fc93a4eebc524ab3533dc3d44bdca29e67309`|
| vLLM005 |60|55|5|`9deb26b12121125e4e315936521af19eee3f25d1`|
| SGLang001 |38|34|4|`bf1fc93a4eebc524ab3533dc3d44bdca29e67309`|
| SGLang002 |53|48|5|Corrected base plus one additional probe commit; see below|
| SGLang003 |53|48|5|`ebdb03767554c5c5769055832263b4cd159d3c6f`|
| SGLang XQA004 |60|55|5|`40b32e491fda7533a36d407ffe87005fbf9ca3a8`|

SGLang002's original manifest has a mistyped `source_git_commit`. Its preserved erratum supplies base commit `09fe81f2236aaa4d85e870342a2cec42bbf61464`;52 entries match that commit. `feature-probes/probe_structured_reasoning.py` matches additional commit `ebdb03767554c5c5769055832263b4cd159d3c6f`. The per-file SHA256 remains the authority. Both original manifest and original erratum bytes are included in the preferred historical snapshot.

## Why a normal checkout can fail hash validation

The repository's `.gitattributes` specifies LF for text/JSON/Python, while Git's system `core.autocrlf` is true. Several local JSON files were written as CRLF and copied to the pod before Git normalization. Git retains LF blobs; the manifests bind the deployed CRLF bytes. A clean LF checkout therefore changes the SHA256 despite preserving JSON meaning.

The repeated CRLF cases are `bench-expanded/tasks.json` and three SGLang helper metadata files (`auth-local-check.json`, `cli-source-check.json`, `source-manifest.json`), plus six run configurations. SGLang001's configuration was already LF. These account for all34 repeated manifest entries. No arbitrary whitespace, BOM, encoding, JSON reserialization or content change was permitted to manufacture a match.

There is also genuine version drift: five earlier manifests contain older `compatibility/sglang-candidate/serve_redhat.py` bytes than the current working copy. Their historical Git blobs match exactly. These files appear in some vLLM manifests because the collector captures the shared deployed directory; their presence does not mean vLLM executed the SGLang launcher. Rebuilding from today's launcher would violate those manifests, even if newline conversion were correct.

## Path mapping

Manifest paths describe the deployed namespace. The audited Git mappings are:

| Deployed manifest path | Git path |
|---|---|
| `<run-id>.json` | `configs/<run-id>.json` |
| `serve_guarded.py`, `run_authenticated.py` | `scripts/<name>` |
| `models.lock.json` | `environment/models.lock.json` |
| `sglang-candidate/<file>` | `compatibility/sglang-candidate/<file>` |
| `environment/vllm-cu132-2deea9af9/<file>` | `environment/<file>` |
| `environment/sglang-0.5.19-cu130/<file>` | Same path |
| Benchmark/helper directories | Same path |
| Supplemental `/workspace/ripple-opt/runs/<...>` | `results/<...>` |

The snapshot preserves the manifest namespace. It is a verified source bundle, not an instruction to extract over a live installation. The launcher/config paths still need the recorded deployment mapping when the primary agent performs a restore.

## Verified historical bundles

`work/repro-inputs/audit_inputs.py` reads Git blobs in binary mode and checks exact bytes first. It permits UTF-8 LF/CRLF conversion only when the resulting bytes match the manifest SHA256 and size. It searches corrected source commits, the recorded current Git snapshot and path history, recording the actual selected commit. A working-tree-only match is reported separately and is never silently treated as a committed source snapshot.

Preferred bundles are under **`work/repro-inputs/snapshots-002/`**, one directory and `.tar` per full run ID. All332 archived input entries were reread from the tar files and hash-verified. Each directory also contains the original input manifest, a provenance manifest, and the original erratum where applicable. Tar headers use stable timestamps/modes. Tar hashes and exact paths are in the detailed audit. The earlier `snapshots-001` are retained as initial audit artifacts; use002 because it additionally preserves the raw erratum.

The helper refuses to replace an existing snapshot directory/archive. It skips materialization if any primary entry lacks a verified Git reconstruction. Local checks also exercised wrong-hash/wrong-size rejection, binary-data handling, path traversal rejection and the explicit environment-path mapping. No audited source was executed.

To make another audit and new snapshot set from the workspace root:

```powershell
& 'C:\Users\Jason\AppData\Local\Python\bin\python3.exe' `
  work/repro-inputs/audit_inputs.py `
  --repo outputs/ripple-inference `
  --output outputs/compatibility/input-reproducibility-audit-next.json `
  --nested `
  --snapshot-root work/repro-inputs/snapshots-next
```

Use a new destination; do not delete or overwrite a prior bundle just to rerun the command.

## Coverage gaps and supplemental evidence

* **vLLM001 and002 have no primary input manifest.** Their archived state/configuration evidence cannot establish the same closed, byte-bound input set retroactively. They were preliminary failures, not the preserved passing baseline.
* Some manifests were captured before later benchmark additions. The SG003 primary manifest does not include the later speed harness/moderate reasoning-v2 workload. Per-benchmark `manifest.json` files record additional `input_sha256` fields. Those were audited separately; the current collector has since been extended to include reasoning-v2 and profiling helpers.
* Across12 supplemental benchmark manifests, **161 entries match committed Git bytes**, nine entries are external tokenizer/template resources, and one entry was working-tree-only at audit time. The one uncommitted item is the newly archived `results/baseline-vllm-dflash-fp8kv-005/inputs-manifest.json`, SHA256 `d97f3bdf3eee14c8f2012c1469ff7873d958ee0fd1275ac2999524ca1a9c7c8c`. Its local bytes match, and all60 inputs recorded inside it reconstruct from Git. The primary agent should preserve that archive in Git, then a later audit can resolve this provenance link from a commit too.
* Supplemental source files added after a run's original source commit are resolved from an explicitly recorded later commit. The audit does not pretend they existed at the original commit or fold them into an older frozen manifest.
* All nine external tokenizer/template hash references agree with the pinned `environment/models.lock.json`. Their actual large/model-directory bytes were not re-downloaded or rehashed locally in this CPU audit. Model payloads and dependency wheels remain outside these source bundles; their pins/hashes and availability govern a complete rebuild.

A source manifest captures the selected files when the collector reads them. It does not prove that no input changed earlier in the run, and a server manifest alone does not bind every later benchmark. Preserve per-test manifests and prepared cases alongside the server snapshot.

## New collector: future runs only

The primary agent's commit **`bb6062196dd269f688ce66a445d5eb90bce2bbb3`** changes `scripts/hash_run_inputs.py` to capture the exact bytes it hashes in deterministic `inputs-snapshot.tar`, with archive SHA256/size stored in the new input manifest. No historical manifests were rewritten. Collector source SHA256: `fc64f9d042cc2cd79f06c408f5e60c3da7339f484d4700dc05d49619e295dd1b`.

The exact Git version passed a local CPU fixture with11 selected files, including LF, CRLF and binary content. Seven checks passed: archive SHA/size, every entry's bytes/hash/size, inclusion of reasoning-v2/profiling inputs, identical tar bytes across identical fixtures, refusal of a rerun after source modification, refusal when only an archive exists, and refusal when only a manifest exists. Existing archive/manifest bytes were unchanged in every collision test. Evidence: `collector-bb60621-validation.json`; test source/fixtures: `work/repro-inputs/validate_collector.py` and `work/repro-inputs/collector-bb60621-fixture/`.

The collector expects the run output directory to exist, consistent with the current launcher flow. It captures each file once and hashes those same bytes for the tar. Files should be frozen during capture; the collector is not a transactional filesystem snapshot. Source normalization, if desired for future runs, must happen **before** capture/deployment rather than by altering an existing manifest's expected hashes.

This validated collector is for future007+ runs under primary-agent ownership. The already frozen006 run must remain unchanged. Preserve each new tar as binary (`-text` in Git attributes when integrating archives), retain its manifest and hash, and validate tar member hashes before restoring into a new deployment directory. This closes the LF/CRLF gap at capture time while the historical reconstruction bundles cover the older runs.
