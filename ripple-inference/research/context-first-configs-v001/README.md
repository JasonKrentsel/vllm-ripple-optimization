# First-configuration single-run validation

Use `results-002` for the scoped reports. A026 and B005 are separate inventories; this package computes no cross-pod ratio or ranking. It reuses the independently cleared original and headroom readers. All 50 group records passed source/control/accounting format checks; quality gates retain every cap and rejected program.

A026 reproduced10/16 eligible original groups and8/9 headroom groups. Its final guard peak was68,613,373,952 bytes, clean exit0. B005 reproduced8/16 original and5/9 headroom groups, final peak68,682,579,968 bytes, clean exit0. These counts do not make either complete suite pass.

The reports distinguish output-generation TPS from reasoning-only TPS, include per-lane token counts/TTFT and aggregate active-output rates, and preserve whole-request draft statistics/common overlap in JSON. No request-wide acceptance is attributed to reasoning alone.

Quality nuance: B005 original coding114K-C1 and headroom coding64K-C2 were rejected for `isinstance`, which the frozen worker omitted. The prompt permits safe builtins without enumerating the subset, so those two outcomes are unresolved evaluator-coverage cases, not demonstrated wrong answers. Original flags remain false. Other naturally completed coding failures actually execute and produce `TypeError` from treating strings as mappings. Any versioned correction is separate work and must revalidate all affected natural outputs equally before new qualification.

`results-001` preserves the first-pass inventory and its exact reporter source; `results-002` adds precise failure classification without changing rates or original gates. Three CPU tests verify that caps remain inconclusive and a missing builtin never silently becomes a correctness pass. Final-code inspection parses syntax only; this analysis does not execute generated programs.
