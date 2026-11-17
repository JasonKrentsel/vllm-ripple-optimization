# Same-pod separate headroom comparison

Separate matched16384 condition, nine frozen groups. Original4096 flags remain unchanged. Same-pod paired output TPS. No new timing formulas. Saved semantic checks are retained, not independently rerun; all caps and missing stages remain visible.

Raw rates below remain diagnostic unless the paired qualification column contains a ratio.

| Group | A / B status | A / B aggregate output TPS | A / B completion tokens by lane | Qualified ratio B/A |
|---|---|---:|---|---:|
| meaningful-coding-4k-c1 | complete_not_qualified / qualified | 136.960 / 157.199 | 6518 / 5311 | unavailable |
| meaningful-coding-4k-c2 | qualified / qualified | 172.981 / 269.221 | 9395,2895 / 3283,2381 | 1.5564 |
| meaningful-general-64k-c2 | qualified / qualified | 149.380 / 165.809 | 4201,2798 / 2457,2728 | 1.1100 |
| meaningful-coding-64k-c2 | complete_not_qualified / complete_not_qualified | 128.336 / 143.283 | 5789,2926 / 2670,3214 | unavailable |
| meaningful-general-114k-c2 | qualified / qualified | 115.907 / 135.905 | 4027,5364 / 4037,4437 | 1.1725 |
| meaningful-coding-32k-c1 | qualified / qualified | 130.431 / 155.591 | 4777 / 5686 | 1.1929 |
| meaningful-general-64k-c1 | qualified / qualified | 138.046 / 200.622 | 2858 / 3761 | 1.4533 |
| meaningful-coding-64k-c1 | complete_not_qualified / complete_not_qualified | 118.087 / 141.439 | 3530 / 9543 | unavailable |
| meaningful-general-114k-c1 | complete_not_qualified / qualified | 142.022 / 215.979 | 16384 / 3690 | unavailable |

General/code primary phase is all output after first cumulative burst; reasoning interior is secondary.
Whole-request speculative acceptance is never attributed to reasoning or final-output phases.
Natural token lengths/content differ; common-overlap rates are descriptive, not steady-state kernel effects.
Context buckets contain different deterministic facts; only within-bucket paired inputs are held fixed.
Memory is a hard constraint, not a ranking score. No universal winner or cross-pod comparison is inferred.
