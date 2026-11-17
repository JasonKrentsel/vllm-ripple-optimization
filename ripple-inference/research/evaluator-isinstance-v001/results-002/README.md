# Offline replay with final B006

This report uses the unchanged independently reviewed 7135 reader and 7b45 worker. It preserves results-001 and all original benchmark flags. There are 76 unique slots: 47 natural completions were replayed under both old/new checkers, 10 caps remain inconclusive, and 19 A027 slots are pending its final archive. All 47 original checker outcomes reproduce.

Only the same two B005 cases recover: original coding 114K C1 and headroom coding 64K C2 lane 0. B006 gains no checker-only pass. Its headroom coding 64K C1 and C2 lane 0 still fail executed cases with TypeError from string indexing. Original and headroom conditions remain separate.

| Configuration | Condition | Coding groups | Original qualified | Supplemental qualified |
|---|---|---:|---:|---:|
| a026 | original | 8 | 5 | 5 |
| a026 | headroom | 5 | 4 | 4 |
| b005 | original | 8 | 2 | 3 |
| b005 | headroom | 5 | 2 | 3 |
| b006 | original | 8 | 4 | 4 |
| b006 | headroom | 5 | 3 | 3 |

Compatibility independently replayed all 47 natural responses under both oracles: 94 complete output objects match. It verified 171 raw hashes, recomputed 39 semantic group gates and 25 paired gates, and confirmed only the two known B005 recoveries. No cross-pod ratio is calculated.
