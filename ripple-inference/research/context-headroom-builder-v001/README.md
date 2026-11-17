# Supplemental context output headroom

This frozen package changes only each selected request's **outer `max_tokens` from 4096 to 16384**. Every message, seed, task, group ID and other field is preserved. The nested task's `max_tokens:4096` remains historical oracle metadata; the frozen external checker does not use it as the request limit. This is a separately reported condition, not a replacement for the original matrix or its failures.

`selection.json` contains nine groups, in the original controller priority order. A026 had five capped groups and B005 six, with two shared groups, so the union is nine (13 requests). Selection was frozen after both original matrices completed and before their next configuration comparisons. `RELEASE.json` records the lists supplied by both owners. Coding64K C1 is included because A capped, despite B's distinct semantic failure; this does not excuse that failure. Coding114K C1 had semantic failures on both and is not included in the cap-only follow-up.

Use the **same** `context-headroom-v001.tar` on both pods. Its twelve flat regular files are the nine group files, `all-prepared.json`, `selection.json`, and `prepared-audit.json`. Restore into a new `prepared/context-headroom-v001` directory. Do not overwrite the original prepared directory or old run evidence. Verify the archive and audit hashes in `RELEASE.json` before traffic, and bind this input epoch in a new run manifest. The frozen source/oracle/runner lock remains `3fa9c3ceb7f3672dbc627b42f5becb9e88d4a85a3ad9c06e074b1509847b7b51`; this package contains no benchmark or serving-code changes.

Exact artifact pins:

- Archive SHA256: `77818341969113338f019606520a4906e15e5965f9ea8fe407b7d74d1c7ccbe0` (6,051,840 bytes).
- New audit SHA256: `d827943b98ad5a8eb72f3ec9a2fde950f57ddd133e1feff6341855aa064db15f`.
- Selection SHA256: `c977f97ac79c3dab79ce7570be274dce1c3f46d94f9fca0675644c01e946e988`.
- Original prepared audit SHA256: `af28fe63affee77dd5dbc87b9b522d5e47ec3d7554a5121847ed93198adb9733`.

To reconstruct the fixture from the exact original prepared files, use a CPU-only environment and the frozen source lock:

```sh
uv run --no-project --python .venv/bin/python -- python -B build.py \
  --prepared /workspace/ripple-opt/prepared/context-matrix-v001 \
  --output /workspace/ripple-opt/prepared/context-headroom-v001 \
  --parent-audit-sha256 af28fe63affee77dd5dbc87b9b522d5e47ec3d7554a5121847ed93198adb9733 \
  --source-lock /workspace/ripple-opt/context-sweep-v001/context-matrix-v001/source-lock.json \
  --source-lock-sha256 3fa9c3ceb7f3672dbc627b42f5becb9e88d4a85a3ad9c06e074b1509847b7b51 \
  --selection selection.json \
  --selection-sha256 c977f97ac79c3dab79ce7570be274dce1c3f46d94f9fca0675644c01e946e988
```

The builder verifies all 17 original prepared-file hashes, including unselected groups; the original preparation source against the frozen lock; tokenizer identity; group/count consistency; and exact per-request structural changes. It rejects unknown/duplicate/path-like selections, context overflow and existing output destinations before writing. No tokenizer, model download, server call or inference occurs. The longest selected prompt plus its new cap is **131071**, below the 131072-token window. Successful fixture construction says nothing about runtime completion, quality, throughput or GPU memory.

Seven real CLI tests passed locally (`tests-cpu.txt`): successful preservation and ordered subset, exact window boundary, overflow, explicit hash refusal, changed unselected input, invalid selection, source-lock mismatch, and overwrite/inside-original refusal. Some tests cover multiple related refusal cases. The actual release was also independently checked against every original per-group JSON object with only the outer cap restored, and all twelve TAR entry byte sequences were compared to their outputs. Tests used Python 3.15 on Windows; source syntax is compatible with Python 3.12. An initial test attempt used the sandbox's inaccessible temporary directory; the final tests explicitly create temporary fixtures beside this package.

Use the existing frozen speed readers for a **separate paired headroom condition**, verifying actual payloads against these prepared hashes. The original context comparison reader intentionally binds the 16-group/4096-cap matrix and must not silently admit this selected subset. Retain every old cap and semantic failure; any new cap, oracle error, missing strict stream evidence or memory violation remains unqualified.
