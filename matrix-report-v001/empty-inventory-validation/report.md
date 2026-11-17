# Saved matrix output-speed report

Raw rates remain visible for failures; comparison ratios appear only after every gate passes. Memory is a constraint, not a score.

Run: `empty-archive-test`

| Stage / plan / cap | Status | Quality | Lane phase TPS | Aggregate active TPS | c2 overlap s | Peak GB | Failed gates |
|---|---|---|---|---:|---:|---:|---|
| general-short-c1 / planned003 / 8192 | missing | missing | — | — | — | — | missing evidence |
| coding-short-c1 / planned003 / 8192 | missing | missing | — | — | — | — | missing evidence |
| general-short-c2 / planned003 / 8192 | missing | missing | — | — | — | — | missing evidence |
| coding-short-c2 / planned003 / 8192 | missing | missing | — | — | — | — | missing evidence |
| reasoning-short-c1 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |
| reasoning-short-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |
| reasoning-32k-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |
| reasoning-128k-c2 / planned003 / 16384 | missing | missing | — | — | — | — | missing evidence |

Secondary reasoning-only phases (diagnostic unless the full request and every gate pass):

| Stage / plan | Lane | Interior tokens | Interior seconds | Interior TPS | First512 TPS | First512 available |
|---|---:|---:|---:|---:|---:|---|

Whole-request speculative counters and cache evidence:

| Stage / plan | Lane | Accepted / proposed / rounds | Proposal meaning | Cache counter coverage | Cache hit deltas |
|---|---:|---|---|---|---|


General/code use post-first-burst output TPS, including reasoning/final/tool output; reasoning uses the conservative reasoning interior. Aggregate is summed phase-token deltas divided by the union of active phase intervals. Acceptance is whole-request only. Sparse cache/process evidence does not independently exclude outside traffic. Exact gate errors, natural lengths, hashes and all labeled counters are retained in JSON. No configuration is automatically promoted.
