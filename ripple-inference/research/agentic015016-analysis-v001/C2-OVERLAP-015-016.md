# C2 overlap addendum

Descriptive client SSE intervals only. Shared-window counts use first/last actual cumulative observations strictly inside the intersection; no time/token interpolation. Existing frozen reasoning boundaries and mixed-burst exclusion are retained.

| Stage / primary phase |Run|Output tokens|Both spans s / union s|Both fraction|One-span lead / tail s|Lane TPS inside common overlap|
|---|---|---|---:|---:|---:|---|
|coding-short-c2 / post_first_burst|015|5961/6299|52.718/55.760|94.5%|0.043/2.998|113.00/109.22|
|coding-short-c2 / post_first_burst|016|5287/6984|44.289/60.484|73.2%|0.040/16.155|119.32/108.08|
|reasoning-128k-c2 / reasoning_inner|015|5340/5713|65.612/106.644|61.5%|37.259/3.773|74.33/79.59|
|reasoning-128k-c2 / reasoning_inner|016|6563/2761|27.625/109.341|25.3%|37.078/44.638|72.90/82.50|
|reasoning-32k-c2 / reasoning_inner|015|4803/5796|51.658/70.515|73.3%|7.095/11.762|91.76/84.68|
|reasoning-32k-c2 / reasoning_inner|016|4517/3312|33.086/53.595|61.7%|7.028/13.481|88.86/93.06|
|reasoning-short-c2 / reasoning_inner|015|5234/3678|41.056/57.416|71.5%|0.043/16.316|85.18/88.14|
|reasoning-short-c2 / reasoning_inner|016|5912/3678|38.574/60.212|64.1%|0.041/21.598|90.64/93.84|
|general-short-c2 / post_first_burst|015|6307/4683|29.762/38.124|78.1%|0.034/8.328|159.90/157.14|
|general-short-c2 / post_first_burst|016|4980/5029|28.852/29.898|96.5%|0.041/1.005|172.48/167.10|

Does not replace whole-block/aggregate metrics, prove steady-state throughput, isolate kernel causes, or attribute whole-request acceptance to a phase. One-span periods include leading prefill asymmetry and ending output-length imbalance; an observed span can contain scheduling stalls.

Both all-output and reasoning-only phase views are retained in JSON, including the exact observed token deltas, measured interval coverage and hashes. Rates inside a shared interval can cover slightly different endpoint observations for each lane; no artificial synchronization or interpolation was added. Whole-output length and generation path can differ between 015 and 016 despite identical inputs.
