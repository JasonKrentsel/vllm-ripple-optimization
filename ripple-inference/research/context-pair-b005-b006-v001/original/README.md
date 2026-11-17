# Same-pod context comparison

Same-pod paired output TPS. No new timing formulas. Saved semantic checks are retained, not independently rerun; all caps and missing stages remain visible.

Raw rates below remain diagnostic unless the paired qualification column contains a ratio.

| Group | A / B status | A / B aggregate output TPS | A / B completion tokens by lane | Qualified ratio B/A |
|---|---|---:|---|---:|
| meaningful-general-4k-c1 | qualified / qualified | 157.822 / 220.703 | 1899 / 1560 | 1.3984 |
| meaningful-general-4k-c2 | qualified / qualified | 261.885 / 396.809 | 2050,1820 / 1619,1495 | 1.5152 |
| meaningful-coding-4k-c1 | complete_not_qualified / complete_not_qualified | 129.026 / 147.282 | 4096 / 4096 | unavailable |
| meaningful-coding-4k-c2 | complete_not_qualified / qualified | 195.382 / 269.270 | 4096,2895 / 3283,2381 | unavailable |
| meaningful-general-32k-c1 | qualified / qualified | 138.229 / 247.654 | 2714 / 2873 | 1.7916 |
| meaningful-general-32k-c2 | qualified / complete_not_qualified | 181.223 / 259.871 | 1954,3643 / 4096,2457 | unavailable |
| meaningful-coding-32k-c1 | complete_not_qualified / complete_not_qualified | 125.797 / 140.953 | 4096 / 4096 | unavailable |
| meaningful-coding-32k-c2 | qualified / complete_not_qualified | 161.894 / 204.880 | 3069,2060 / 4096,3942 | unavailable |
| meaningful-general-64k-c1 | qualified / qualified | 138.048 / 200.566 | 2858 / 3761 | 1.4529 |
| meaningful-general-64k-c2 | qualified / qualified | 132.378 / 165.775 | 4093,1728 / 2457,2728 | 1.2523 |
| meaningful-coding-64k-c1 | complete_not_qualified / complete_not_qualified | 118.111 / 121.624 | 3530 / 4096 | unavailable |
| meaningful-coding-64k-c2 | complete_not_qualified / qualified | 124.639 / 156.724 | 4096,2926 / 4095,3413 | unavailable |
| meaningful-general-114k-c1 | complete_not_qualified / qualified | 129.432 / 215.688 | 4096 / 3690 | unavailable |
| meaningful-general-114k-c2 | complete_not_qualified / complete_not_qualified | 111.882 / 130.616 | 4027,4096 / 4033,4096 | unavailable |
| meaningful-coding-114k-c1 | complete_not_qualified / qualified | 105.718 / 129.539 | 4060 / 2352 | unavailable |
| meaningful-coding-114k-c2 | qualified / qualified | 91.264 / 88.980 | 3476,2910 / 2839,2446 | 0.9750 |

General/code primary phase is all output after first cumulative burst; reasoning interior is secondary.
Whole-request speculative acceptance is never attributed to reasoning or final-output phases.
Natural token lengths/content differ; common-overlap rates are descriptive, not steady-state kernel effects.
Context buckets contain different deterministic facts; only within-bucket paired inputs are held fixed.
Memory is a hard constraint, not a ranking score. No universal winner or cross-pod comparison is inferred.
