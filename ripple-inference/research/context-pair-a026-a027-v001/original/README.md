# Same-pod context comparison

Same-pod paired output TPS. No new timing formulas. Saved semantic checks are retained, not independently rerun; all caps and missing stages remain visible.

Raw rates below remain diagnostic unless the paired qualification column contains a ratio.

| Group | A / B status | A / B aggregate output TPS | A / B completion tokens by lane | Qualified ratio B/A |
|---|---|---:|---|---:|
| meaningful-general-4k-c1 | qualified / qualified | 225.609 / 217.064 | 2035 / 2259 | 0.9621 |
| meaningful-general-4k-c2 | qualified / qualified | 390.476 / 372.135 | 1619,1495 / 1897,2328 | 0.9530 |
| meaningful-coding-4k-c1 | complete_not_qualified / qualified | 155.705 / 162.994 | 4096 / 3735 | unavailable |
| meaningful-coding-4k-c2 | qualified / complete_not_qualified | 265.247 / 254.244 | 3291,2381 / 4096,3265 | unavailable |
| meaningful-general-32k-c1 | qualified / qualified | 199.659 / 211.975 | 3130 / 2562 | 1.0617 |
| meaningful-general-32k-c2 | qualified / qualified | 287.053 / 411.513 | 2924,3116 / 3051,2620 | 1.4336 |
| meaningful-coding-32k-c1 | qualified / qualified | 169.067 / 151.131 | 2789 / 2513 | 0.8939 |
| meaningful-coding-32k-c2 | qualified / qualified | 205.706 / 243.769 | 2952,2675 / 2818,3890 | 1.1850 |
| meaningful-general-64k-c1 | complete_not_qualified / qualified | 196.481 / 196.616 | 4096 / 3215 | unavailable |
| meaningful-general-64k-c2 | complete_not_qualified / qualified | 183.536 / 394.521 | 2457,4096 / 2749,2880 | unavailable |
| meaningful-coding-64k-c1 | complete_not_qualified / qualified | 142.673 / 126.162 | 4096 / 2720 | unavailable |
| meaningful-coding-64k-c2 | qualified / complete_not_qualified | 132.465 / 239.254 | 2683,3099 / 4096,4096 | unavailable |
| meaningful-general-114k-c1 | qualified / qualified | 165.572 / 166.134 | 3963 / 2907 | 1.0034 |
| meaningful-general-114k-c2 | complete_not_qualified / complete_not_qualified | 130.965 / 224.852 | 4033,4096 / 3150,4096 | unavailable |
| meaningful-coding-114k-c1 | complete_not_qualified / qualified | 128.794 / 148.040 | 3789 / 3224 | unavailable |
| meaningful-coding-114k-c2 | qualified / complete_not_qualified | 89.683 / 184.966 | 2571,2734 / 4096,2792 | unavailable |

General/code primary phase is all output after first cumulative burst; reasoning interior is secondary.
Whole-request speculative acceptance is never attributed to reasoning or final-output phases.
Natural token lengths/content differ; common-overlap rates are descriptive, not steady-state kernel effects.
Context buckets contain different deterministic facts; only within-bucket paired inputs are held fixed.
Memory is a hard constraint, not a ranking score. No universal winner or cross-pod comparison is inferred.
