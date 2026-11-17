# FlashInfer autotune environment identity after offline restore

The new cold014 namespace `ed76a4cc5f7b6139` is consistent with an exact-wheel reinstall. FlashInfer 0.7.4 fingerprints installed **RECORD text**, not just package versions. All seven compiler-stack distributions have different installed RECORD text hashes in the original and restored provenance. Their versions and WHEEL/METADATA checks match, and neither environment records `direct_url.json` for these seven packages. Keep the fresh namespace and its newly tuned entries; do not rewrite the manifest or force the original namespace.

This is an explanation of cache identity, not a claim that differing RECORD rows have been audited or that every installed code byte was independently compared. The available records contain RECORD hashes, not the complete original/restored RECORD texts. Exact differing rows remain unexamined.

## Exact implementation

The archived `flashinfer_python-0.7.4-py3-none-any.whl` has SHA256 `a051a62e09a2738e8b0de47a1944fd2f0f3eff01b728b662141ea660cb09dd32`. The following implementation was read directly from that wheel; the existing source snapshots for the latter two files are byte-identical to the wheel.

1. [`flashinfer/jit/cute_dsl_core.py`, `_get_cute_dsl_version`, lines 44–80](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/jit/cute_dsl_core.py#L44) scans `importlib.metadata.distributions()`. It selects `torch`, `apache-tvm-ffi`, and every distribution whose normalized name starts with `nvidia-cutlass-dsl`. For each distribution it computes:

   ```python
   sha256(json.dumps([
       dist.read_text("RECORD"),
       dist.read_text("direct_url.json"),
   ]).encode()).hexdigest()
   ```

   It sorts `name==version:hash` strings, prepends `sys.implementation.cache_tag` and `sysconfig.get_config_var("SOABI")`, and joins them with semicolons. The function is cached once per process. The selected seven packages are TVM-FFI 0.1.11, Torch 2.14.0+cu132, and CUTLASS DSL 4.8.0 main/base/core/cu12/cu13 distributions.

2. [`flashinfer/autotuner/autotuner.py`, `_collect_metadata`, lines 314–373](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/autotuner/autotuner.py#L314) puts that string into `cutlass_dsl_version`, alongside FlashInfer, Torch CUDA, cuBLAS, cuDNN backend/frontend, and GPU-name fields. Failure to compute the DSL fingerprint produces `unknown`.

3. [`flashinfer/autotune_cache.py`, `_canonical_json` and `ManagedAutotuneCache.__init__`, lines 248–249 and 356–371](https://github.com/flashinfer-ai/flashinfer/blob/77039051b0be921788dc2784ec41423b558878ec/flashinfer/autotune_cache.py#L356) adds `cache_schema: "v2"`, JSON-serializes with sorted keys and compact separators, SHA256-hashes that JSON, and takes the first 16 hexadecimal characters. The storage path is `<root>/v2/<environment-hash>`. Measurement-policy fields, when explicitly provided, also participate in the manifest. The root directory itself is placement, not identity.

The original archived manifest recomputes exactly to `01b730f277a7731d`. The parent reports that cold014's new manifest differs only in the seven package hashes inside `cutlass_dsl_version`; the new manifest has not been independently copied into this audit.

## What can change this fingerprint

| Change | Direct input to this fingerprint? | Consequence |
|---|---|---|
| RECORD contents, including row order or installer-added rows | Yes, complete text | May change identity while wheel payload remains unchanged |
| `direct_url.json` presence/content, including a local path or VCS revision | Yes, complete text | Can change identity even when package version is unchanged |
| Venv/site-packages root | No | Can affect identity indirectly if written into provenance or into a generated script whose hash appears in RECORD |
| File modification time | No | A timestamp change alone does not affect this function |
| Actual package source or binary bytes | Not read by this function | Only represented indirectly by recorded hashes; modifying a file without updating RECORD can escape this identity check |
| Python ABI/cache tag; selected distribution name/version | Yes | Changes identity |
| System `CUDA_HOME`/nvcc | No, for this DSL fingerprint | Other compiled-kernel caches and the serving toolchain can still depend on them |

`Distribution.read_text` uses text semantics; our original provenance recorder and restored environment verifier use the same text-hash convention. A raw CRLF/LF difference alone is normalized before comparison. RECORD is an installed-file CSV containing paths, content hashes, and sizes; installer-generated metadata and script entries can legitimately change after reinstall. This explains why exact versions and wheel/METADATA identity do not imply identical installed RECORD text. [Installed-project metadata specification](https://packaging.python.org/en/latest/specifications/recording-installed-packages/#the-record-file).

The source also explicitly warns that, with both CUDA-family DSL variants installed, a driver change may select another backend **without** changing this fingerprint. A changed driver/backend still needs separate compatibility checks and cache reset. Matching this ID is not sufficient proof of an identical execution environment.

## Saved evidence

The original provenance is `outputs/ripple-inference/environment/provenance.json`; restored checks are `outputs/dependency-archives/vllm-2deea9af-001/offline-restore-001/environment-check.json`. Both have no `direct_url.json` for the seven packages. The table shows the first 16 characters of each full RECORD text SHA256; the full hashes remain in those files.

| Distribution | Original RECORD SHA256 prefix | Restored RECORD SHA256 prefix |
|---|---|---|
| apache-tvm-ffi | `a4639dc2d8918fd8` | `af3a9406039368e85` |
| nvidia-cutlass-dsl | `debf74ba689bf5a0` | `012bf1fc94e4fbce` |
| nvidia-cutlass-dsl-libs-base | `5f3e0aad028d0146` | `61441dd42b2dc81d` |
| nvidia-cutlass-dsl-libs-core | `6226390d93665ac3` | `c32883673d24377e` |
| nvidia-cutlass-dsl-libs-cu12 | `138e2fcc7f001cc6` | `7e0c6099f933d411` |
| nvidia-cutlass-dsl-libs-cu13 | `9921e1894d16cb5a` | `382f1d14f1e36db3` |
| torch | `ce0027db9e065767` | `be5ab02b66ae1e6c` |

Local wheel-extracted source hashes:

| File | SHA256 |
|---|---|
| `flashinfer/jit/cute_dsl_core.py` | `38ff46e48e550642757a802148ec6a48a90df2592988fc23eba4a409cbda2193` |
| `flashinfer/autotuner/autotuner.py` | `ec6cd1736424931bb9db0682f556c9188ab1547d11f89dc4e28c0aca346c73da` |
| `flashinfer/autotune_cache.py` | `360bfb526325633c3af612f0eaffef5c2d3a7655024a1790a6db3bee3c8996ae` |

## Reproducibility consequence

Keep the wheel archive, exact restore command, verified package report, new manifest, and newly generated tactic entries. The parent reports 24 fresh CUTLASS entries under the new ID. A fresh autotune can choose different tactics due to measurement variation; use subsequent clean matched runs to assess performance. Do not describe equivalent wheel restoration as identical cached tactic replay.

If exact installed-payload verification is needed later, compare the seven original/restored RECORD CSVs, distinguish installer-generated metadata/scripts/bytecode from wheel payload, and hash the installed payload against the archived wheel members. A RECORD change alone is neither a binary-regression proof nor a reason to bypass FlashInfer's separation. No GPU operations, remote mutations, or cache edits were performed for this audit.

Parent runtime update, recorded separately from this source audit: cold014 reached service readiness after 987.095 seconds; all four smoke checks and the dual-128K capacity check passed, with 64 running samples, 16.857 seconds of overlap, zero measured preemptions, and a sampled whole-device peak of 67,762,585,600 bytes. Natural reasoning validation was still pending when this document was written. Those observations do not yet rank its speed against another environment.
