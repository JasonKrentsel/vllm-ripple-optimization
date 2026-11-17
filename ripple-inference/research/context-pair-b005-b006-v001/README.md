# Same-Pod-B width 7 and width 15 comparison

Both runs used the same GPU, target, FP8 target KV, online FP8 draft weights and BF16 draft KV. The candidate changes seven to 15 draft candidates and extends graph capture to 32. Every one of the 37 actual request payloads across the two separately frozen conditions is byte-identical between runs. All reasoning outputs differ; natural lengths and final code can differ. These are single-trial deployable-configuration comparisons, not isolated kernel effects.

The unchanged frozen checkers qualify 6/16 original pairs and 5/9 headroom pairs. The separately reviewed isinstance correction adds only original coding 114K C1, giving 7/16 original pairs; headroom stays 5/9 because the candidate still fails coding 64K C2. The tables retain original and supplemental qualification separately. TPS in unqualified rows is diagnostic only and must not be ranked. No cap or functional failure is dropped, and no average combines the two output-cap conditions.

Original run totals were 8/16 versus 10/16, and headroom 5/9 versus 7/9. With the separate coding builtin supplement, the baseline totals become 9/16 and 6/9; candidate totals remain 10/16 and 7/9. Candidate original 32K C2 general and coding cap despite baseline success. Two candidate headroom coding outputs still fail executable cases.

The strict whole-GPU peaks are 68,682,579,968 and 68,615,471,104 bytes, both below 70,000,000,000. Memory is a qualification constraint, not a score. Source/model/tokenizer/prepared bindings, owned reset and idle/cache counters, PID continuity, raw strict streaming accounting, prompt counts and C2 output overlap passed for the qualified groups. The B reset uses the explicitly disclosed older ownership proof; neither a stronger process proof nor 72GB-card performance is inferred.

## Original 4096 output cap

| Group | Output TPS, 005 → 006 | Completion counts, 005 → 006 | Original paired change | Supplemental paired change |
|---|---:|---|---:|---:|
| general-4k-c1 | 157.82→220.70 | [1899]→[1560] | +39.84% | +39.84% |
| general-4k-c2 | 261.89→396.81 | [2050, 1820]→[1619, 1495] | +51.52% | +51.52% |
| coding-4k-c1 | 129.03→147.28 | [4096]→[4096] | unqualified | unqualified |
| coding-4k-c2 | 195.38→269.27 | [4096, 2895]→[3283, 2381] | unqualified | unqualified |
| general-32k-c1 | 138.23→247.65 | [2714]→[2873] | +79.16% | +79.16% |
| general-32k-c2 | 181.22→259.87 | [1954, 3643]→[4096, 2457] | unqualified | unqualified |
| coding-32k-c1 | 125.80→140.95 | [4096]→[4096] | unqualified | unqualified |
| coding-32k-c2 | 161.89→204.88 | [3069, 2060]→[4096, 3942] | unqualified | unqualified |
| general-64k-c1 | 138.05→200.57 | [2858]→[3761] | +45.29% | +45.29% |
| general-64k-c2 | 132.38→165.78 | [4093, 1728]→[2457, 2728] | +25.23% | +25.23% |
| coding-64k-c1 | 118.11→121.62 | [3530]→[4096] | unqualified | unqualified |
| coding-64k-c2 | 124.64→156.72 | [4096, 2926]→[4095, 3413] | unqualified | unqualified |
| general-114k-c1 | 129.43→215.69 | [4096]→[3690] | unqualified | unqualified |
| general-114k-c2 | 111.88→130.62 | [4027, 4096]→[4033, 4096] | unqualified | unqualified |
| coding-114k-c1 | 105.72→129.54 | [4060]→[2352] | unqualified | +22.53% |
| coding-114k-c2 | 91.26→88.98 | [3476, 2910]→[2839, 2446] | -2.50% | -2.50% |

## Selected 16384 output headroom

| Group | Output TPS, 005 → 006 | Completion counts, 005 → 006 | Original paired change | Supplemental paired change |
|---|---:|---|---:|---:|
| coding-4k-c1 | 136.96→157.20 | [6518]→[5311] | unqualified | unqualified |
| coding-4k-c2 | 172.98→269.22 | [9395, 2895]→[3283, 2381] | +55.64% | +55.64% |
| general-64k-c2 | 149.38→165.81 | [4201, 2798]→[2457, 2728] | +11.00% | +11.00% |
| coding-64k-c2 | 128.34→143.28 | [5789, 2926]→[2670, 3214] | unqualified | unqualified |
| general-114k-c2 | 115.91→135.91 | [4027, 5364]→[4037, 4437] | +17.25% | +17.25% |
| coding-32k-c1 | 130.43→155.59 | [4777]→[5686] | +19.29% | +19.29% |
| general-64k-c1 | 138.05→200.62 | [2858]→[3761] | +45.33% | +45.33% |
| coding-64k-c1 | 118.09→141.44 | [3530]→[9543] | unqualified | unqualified |
| general-114k-c1 | 142.02→215.98 | [16384]→[3690] | unqualified | unqualified |

## Reasoning and finite-pair effects

The separate natural utility coding task completes correctly on both configurations. Its reasoning interior is 115.665→127.452 tokens/s, measuring 5365 tokens over 46.384 seconds and 5815 over 45.625 seconds. The first 512 reasoning window is 101.214→103.292 tokens/s. Full output is 118.342→132.334 tokens/s, with 5704→6180 completion tokens. Strict counters/final usage and saved quality pass; utility rates are descriptive phase evidence here, outside the context/reset qualification and invoice 96-case supplement.

For this utility, whole-request verification rounds are 1201→1135, accepted drafts 4502→5045, and proposed drafts 8407→17025. Mean accepted length including the nominal bonus is 4.749→5.445 while draft acceptance rate falls 53.55%→29.63%. The wider draft improves useful accepted tokens per round despite a lower acceptance fraction. These counters cover the whole request, not the reasoning phase.

Headroom 4K coding C2 rises 172.98→269.22 aggregate tokens/s, but completion counts change 9395/2895→3283/2381 and simultaneous output spans rise 32.6%→84.6% of the union. Within the observed shared interval, lane rates are 115.14/123.72→140.36/132.95 tokens/s. Thus the 55.6% aggregate gain includes a much shorter unmatched tail; it is not a 55.6% steady-state decoder claim.

Original 114K coding C2 falls 91.26→88.98 aggregate tokens/s. Common-overlap rates are 94.68/109.32→124.99/103.44; overlap fractions are 32.8%→30.8%. Different natural trajectories, completion lengths and leading decode while another prompt prefills affect the whole interval. Per-lane reasoning rates can be strongly asymmetric; all measured phases, exact endpoint counts and overlap durations remain in JSON/CSV. No interpolation is used.

Wider speculation is promising for general output speed and some coding cases, but it is not a universal winner: one qualified long-code pair regresses and several correctness/cap gates differ. Final heldout validation and the same-Pod-A prefill comparison remain separate requirements.

Independent review cleared the exact summary helper `ff324f6a...` and revalidator `7135c473...`, passed all four paired-gate tests, verified 94 complete oracle outputs and 171 raw hashes, and recomputed all 39 semantic and 25 paired gates. The only additional qualified pair is the separately labeled original coding 114K C1 supplement.
