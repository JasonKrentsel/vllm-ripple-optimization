# All-output context speed view

This separate view follows the latest user instruction: answer grades are annotations, not speed-ranking gates. Target and draft quantization remain fixed. The previous graded and evaluator-supplement reports are unchanged. No inference, answer evaluation or model rerun was performed.

The unchanged frozen readers were rerun against the archived source/control/raw-stream evidence; all four outputs exactly matched the earlier immutable reports. All 50 paired groups retain valid generated-output speed measurements after removing answer-grade and natural-EOS exclusions. Transport completion, final token reconciliation, interval/512-window coverage, exact inputs, cache/process controls, memory and concurrent overlap remain required.

A capped stream can have valid output TPS. It is not a naturally completed task, and its rate must not be labeled successful-task throughput. Natural lengths and trajectories differ, including repeated or capped outputs. No answer equivalence, universal winner or isolated-kernel effect is implied. The 50 rows are separate conditions; no pooled average treats repeated headroom cases as independent observations.

Primary general/code TPS is post-first-burst output, including reasoning and final text. The JSON and 148-lane CSV retain reasoning-only rates, first 512 windows, output lengths, original grades, caps, whole-request acceptance, memory and overlap. Whole-request acceptance is not attributed to a reasoning phase.

## a026-a027 / original

| Group | Output TPS A→B | Measured change | Completion counts A→B | Capped lanes A/B |
|---|---:|---:|---|---:|
| general-4k-c1 | 225.61→217.06 | -3.79% | [2035]→[2259] | 0/0 |
| general-4k-c2 | 390.48→372.13 | -4.70% | [1619, 1495]→[1897, 2328] | 0/0 |
| coding-4k-c1 | 155.71→162.99 | +4.68% | [4096]→[3735] | 1/0 |
| coding-4k-c2 | 265.25→254.24 | -4.15% | [3291, 2381]→[4096, 3265] | 0/1 |
| general-32k-c1 | 199.66→211.97 | +6.17% | [3130]→[2562] | 0/0 |
| general-32k-c2 | 287.05→411.51 | +43.36% | [2924, 3116]→[3051, 2620] | 0/0 |
| coding-32k-c1 | 169.07→151.13 | -10.61% | [2789]→[2513] | 0/0 |
| coding-32k-c2 | 205.71→243.77 | +18.50% | [2952, 2675]→[2818, 3890] | 0/0 |
| general-64k-c1 | 196.48→196.62 | +0.07% | [4096]→[3215] | 1/0 |
| general-64k-c2 | 183.54→394.52 | +114.96% | [2457, 4096]→[2749, 2880] | 1/0 |
| coding-64k-c1 | 142.67→126.16 | -11.57% | [4096]→[2720] | 1/0 |
| coding-64k-c2 | 132.47→239.25 | +80.62% | [2683, 3099]→[4096, 4096] | 0/2 |
| general-114k-c1 | 165.57→166.13 | +0.34% | [3963]→[2907] | 0/0 |
| general-114k-c2 | 130.97→224.85 | +71.69% | [4033, 4096]→[3150, 4096] | 1/1 |
| coding-114k-c1 | 128.79→148.04 | +14.94% | [3789]→[3224] | 0/0 |
| coding-114k-c2 | 89.68→184.97 | +106.25% | [2571, 2734]→[4096, 2792] | 0/1 |

## a026-a027 / headroom

| Group | Output TPS A→B | Measured change | Completion counts A→B | Capped lanes A/B |
|---|---:|---:|---|---:|
| coding-4k-c1 | 160.65→162.67 | +1.26% | [4691]→[3735] | 0/0 |
| coding-4k-c2 | 265.40→244.37 | -7.92% | [3291, 2381]→[6586, 4069] | 0/0 |
| general-64k-c2 | 192.15→360.77 | +87.75% | [3105, 3347]→[3326, 4713] | 0/0 |
| coding-64k-c2 | 147.39→186.53 | +26.56% | [2916, 3214]→[6072, 2504] | 0/0 |
| general-114k-c2 | 106.22→253.14 | +138.31% | [3155, 3015]→[3563, 4631] | 0/0 |
| coding-32k-c1 | 169.05→151.11 | -10.61% | [2789]→[2513] | 0/0 |
| general-64k-c1 | 201.70→196.69 | -2.48% | [6221]→[3215] | 0/0 |
| coding-64k-c1 | 146.70→126.15 | -14.01% | [4674]→[2720] | 0/0 |
| general-114k-c1 | 165.51→165.89 | +0.23% | [3963]→[2907] | 0/0 |

## b005-b006 / original

| Group | Output TPS A→B | Measured change | Completion counts A→B | Capped lanes A/B |
|---|---:|---:|---|---:|
| general-4k-c1 | 157.82→220.70 | +39.84% | [1899]→[1560] | 0/0 |
| general-4k-c2 | 261.89→396.81 | +51.52% | [2050, 1820]→[1619, 1495] | 0/0 |
| coding-4k-c1 | 129.03→147.28 | +14.15% | [4096]→[4096] | 1/1 |
| coding-4k-c2 | 195.38→269.27 | +37.82% | [4096, 2895]→[3283, 2381] | 1/0 |
| general-32k-c1 | 138.23→247.65 | +79.16% | [2714]→[2873] | 0/0 |
| general-32k-c2 | 181.22→259.87 | +43.40% | [1954, 3643]→[4096, 2457] | 0/1 |
| coding-32k-c1 | 125.80→140.95 | +12.05% | [4096]→[4096] | 1/1 |
| coding-32k-c2 | 161.89→204.88 | +26.55% | [3069, 2060]→[4096, 3942] | 0/1 |
| general-64k-c1 | 138.05→200.57 | +45.29% | [2858]→[3761] | 0/0 |
| general-64k-c2 | 132.38→165.78 | +25.23% | [4093, 1728]→[2457, 2728] | 0/0 |
| coding-64k-c1 | 118.11→121.62 | +2.97% | [3530]→[4096] | 0/1 |
| coding-64k-c2 | 124.64→156.72 | +25.74% | [4096, 2926]→[4095, 3413] | 1/0 |
| general-114k-c1 | 129.43→215.69 | +66.64% | [4096]→[3690] | 1/0 |
| general-114k-c2 | 111.88→130.62 | +16.74% | [4027, 4096]→[4033, 4096] | 1/1 |
| coding-114k-c1 | 105.72→129.54 | +22.53% | [4060]→[2352] | 0/0 |
| coding-114k-c2 | 91.26→88.98 | -2.50% | [3476, 2910]→[2839, 2446] | 0/0 |

## b005-b006 / headroom

| Group | Output TPS A→B | Measured change | Completion counts A→B | Capped lanes A/B |
|---|---:|---:|---|---:|
| coding-4k-c1 | 136.96→157.20 | +14.78% | [6518]→[5311] | 0/0 |
| coding-4k-c2 | 172.98→269.22 | +55.64% | [9395, 2895]→[3283, 2381] | 0/0 |
| general-64k-c2 | 149.38→165.81 | +11.00% | [4201, 2798]→[2457, 2728] | 0/0 |
| coding-64k-c2 | 128.34→143.28 | +11.65% | [5789, 2926]→[2670, 3214] | 0/0 |
| general-114k-c2 | 115.91→135.91 | +17.25% | [4027, 5364]→[4037, 4437] | 0/0 |
| coding-32k-c1 | 130.43→155.59 | +19.29% | [4777]→[5686] | 0/0 |
| general-64k-c1 | 138.05→200.62 | +45.33% | [2858]→[3761] | 0/0 |
| coding-64k-c1 | 118.09→141.44 | +19.78% | [3530]→[9543] | 0/0 |
| general-114k-c1 | 142.02→215.98 | +52.07% | [16384]→[3690] | 1/0 |

A026→A027 compares standard 15 draft candidates/batch 1024 with the same draft configuration at batch 2048 plus long-prefill threshold 1024. B005→B006 compares 7 with 15 draft candidates, together with the necessary larger graph capture. These remain same-pod comparisons; there is no cross-pod ratio.

The earlier scheduling interpretation remains useful without grade gating: balanced prefill strongly improves long C2 output intervals, while several C1 coding/reasoning intervals are slower. Standard versus fair profiles are workload choices. The semantic annotations no longer disqualify their measured output rates; caps and trajectory differences still describe what the measurement covers.

Review status: independent source review cleared the policy gate at source SHA `026f1d482dfccacbe185f3479a2bf07ffb2b476c9cfd3baa8fa18b6eab4940c0`. The three focused CPU tests pass. The reused measurement readers and immutable inputs were reviewed previously.
