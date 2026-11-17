# Final heldout v002 collector review

Cleared the three-line collector extension, exact working-file SHA256 `b7d8800c871a6f17387cf64500487700b268b0f6006dd0a75b8a00833654339f`. No production files, remote state, GPU jobs, or heldout inference were changed or executed by this review.

The diff adds the `final-validation-v002/source-lock.json` closure and the two new directory enumeration entries. After CRLF/LF normalization, removing precisely those three lines reproduces the parent collector at commit `5cf0bacd5e2868e190659b10aab12141c3e225dc`. Existing collector logic is unchanged.

`run_review.py` invokes the actual unmodified collector CLI with `--root` against temporary CPU fixtures. The real v002 release TAR (`dae569606fe57d6b9a4a066e7936c95ece0e76db40cb67cb7445755fa2bb5e0d`) supplies 27 files; five external dependencies use their exact locked bytes. The source lock itself is pinned at `b9d0233eedafb765a32bfa86ea5eb5dfd103b106c6d1794ddd049774c30f50ad`. The task JSON is hash-checked and copied as bytes; it is not parsed or consumed as a task.

Three tests establish:

- All 31 lock references plus the lock itself appear with exact SHA256 values. The full 37-file fixture snapshot passes archive-size/hash validation and the existing strict materializer; every restored path, size, hash, and byte matches its input.
- Each of the five external dependencies is separately modified. Every collection fails with a dependency hash mismatch before writing either a manifest or TAR.
- An existing snapshot cannot be overwritten; both old outputs remain byte-identical. A legacy fixture without v002 produces the same entries before and after the extension, apart from the collector's own changed source bytes.

The fixture also supplies an explicitly synthetic legacy `matrix-plan-003/source-manifest.json` because existing collector rules require that manifest when the directory exists. It refers only to the exact task bytes. This scaffolding is not the production matrix manifest and is not evidence of full production-directory closure. Production closure still needs its real legacy manifest/dependencies, as before. Synthetic guard/config/model-lock files are never executed. Temporary roots are removed after each test; their archive digest and materializer report remain in `REVIEW.json`.

Run from the workspace root with the already installed isolated Python via uv:

```powershell
$env:UV_CACHE_DIR=(Join-Path (Get-Location) 'work/fp8-profile017/.uv-cache')
& 'C:/Users/Jason/.local/bin/uv.exe' run --no-project --python outputs/compatibility/draft-fp8-integration-v001/.venv/Scripts/python.exe -- python -B outputs/worktrees/fp8-profile/ripple-inference/research/collector-final-v002-review-v001/run_review.py
```

The test pins both collector revisions, release bytes and source-lock bytes. Windows CPU execution proves byte preservation and CLI refusal behavior; it is not a GPU or Linux serving validation.
