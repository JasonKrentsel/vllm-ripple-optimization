# Same-pod separate headroom comparison

Separate matched16384 condition, nine frozen groups. Original4096 flags remain unchanged. Same-pod paired output TPS. No new timing formulas. Saved semantic checks are retained, not independently rerun; all caps and missing stages remain visible.

Raw rates below remain diagnostic unless the paired qualification column contains a ratio.

| Group | A / B status | A / B aggregate output TPS | A / B completion tokens by lane | Qualified ratio B/A |
|---|---|---:|---|---:|
| meaningful-coding-4k-c1 | qualified / qualified | 160.646 / 162.667 | 4691 / 3735 | 1.0126 |
| meaningful-coding-4k-c2 | qualified / complete_not_qualified | 265.404 / 244.373 | 3291,2381 / 6586,4069 | unavailable |
| meaningful-general-64k-c2 | qualified / qualified | 192.152 / 360.769 | 3105,3347 / 3326,4713 | 1.8775 |
| meaningful-coding-64k-c2 | complete_not_qualified / qualified | 147.387 / 186.534 | 2916,3214 / 6072,2504 | unavailable |
| meaningful-general-114k-c2 | qualified / qualified | 106.222 / 253.136 | 3155,3015 / 3563,4631 | 2.3831 |
| meaningful-coding-32k-c1 | qualified / qualified | 169.054 / 151.115 | 2789 / 2513 | 0.8939 |
| meaningful-general-64k-c1 | qualified / qualified | 201.701 / 196.692 | 6221 / 3215 | 0.9752 |
| meaningful-coding-64k-c1 | qualified / qualified | 146.702 / 126.149 | 4674 / 2720 | 0.8599 |
| meaningful-general-114k-c1 | qualified / qualified | 165.508 / 165.891 | 3963 / 2907 | 1.0023 |

General/code primary phase is all output after first cumulative burst; reasoning interior is secondary.
Whole-request speculative acceptance is never attributed to reasoning or final-output phases.
Natural token lengths/content differ; common-overlap rates are descriptive, not steady-state kernel effects.
Context buckets contain different deterministic facts; only within-bucket paired inputs are held fixed.
Memory is a hard constraint, not a ranking score. No universal winner or cross-pod comparison is inferred.
