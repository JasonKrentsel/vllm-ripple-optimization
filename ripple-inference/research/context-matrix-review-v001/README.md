# Corrected context release002 cleared for matched tuning

No remaining source-review blocker was found in commit `87b99f07ed590162268b251a46615b4eb95e6c60`, source lock `3fa9c3ceb7f3672dbc627b42f5becb9e88d4a85a3ad9c06e074b1509847b7b51`. This is clearance of the fixture/oracle/measurement implementation, not measured model quality or throughput.

The independent reviewer ran all six supplied CPU tests successfully in5.400 seconds. The release TAR SHA `a6dc93a16b19e69ffb9ea011a7812a2aaeea4ad2a35ca553c555cded0e1a8c01`, all61 source-lock entries and all62 TAR members were checked. No duplicate, extra or link entries were accepted. The worker remains the reviewed While-capable SHA `fba76a2b81dd420d5317861be69c8d966f787f5891520e3b46213a4b894cf22c`.

## Finding resolved before timing

The initial coding task required all output values to be integers, while the inherited worker compared Python values using `==`. Integer-valued floats or Boolean zero could therefore satisfy a numeric expected value despite violating the contract. The corrected external oracle adds an exact key-set and `type(value) is int` check to every one of the96 returned case results. It keeps the worker, test inputs, transport and measurement formulas unchanged. Tests reject both deliberately float-valued and Boolean-valued variants. A separate reviewer diagnostic also confirms the corrected oracle rejects an otherwise numerically correct all-float result; its source/oracle hashes and observed types are in `CORRECTED-FLOAT-COUNTEREXAMPLE.json`.

The original release remains preserved by its author. Only corrected release002 is cleared for timed runs. Prepared message generation did not change; nonetheless owners must bind the updated package source lock and prepared audit explicitly before traffic.

## Meaningful context and controls

General tasks require selecting the latest revisions of16 accounts whose records are distributed across the export and summing their quotas. The answer cannot be derived from the trailing instruction alone. Coding tasks require12 catalog prices/weights, three regional shipping policies and the member discount from separate records across the repository export. The96 executable cases cover every SKU/region/member combination, empty/zero inputs, duplicates and deterministic mixed baskets. The reference arithmetic is independent of the submitted function; no generated code runs in the controller process.

The general JSON oracle rejects duplicate keys, wrong key/value structure, wrong sums and integer/Boolean/float mismatches through canonical equality. The coding oracle uses the isolated pinned worker with the existing process limits and parent timeout. Source-lock verification refuses changed or missing dependencies. No new inference or GPU access occurred during this review.

The runner diff from the frozen speed benchmark only changes accepted context labels, the default external oracle, prepared-natural-input enforcement and context metadata. Token-stream formulas, transport, concurrent barriers and memory gates remain unchanged. Actual rendered-token counts are checked during preparation and again before requests. Natural4096 output caps and the frozen512-token measured-window requirement remain gates; capped, wrong or too-short outputs must not receive a sustained-speed ranking.

There are16 groups/24 requests: two categories × four prompt targets × C1/C2. C1 lane0 and C2 lane0 share the exact task/document within a bucket; lane1 uses independent facts. The source-lock/actual-tokenizer/prepared files must be identical across configurations, with a recorded reset and raw post-stage cache/process evidence per group. The older fixed-stage cache wrapper must not be assumed to understand these new labels.

Limits are explicit: fixture seeds are not sampling seeds; the runner uses matched temperature0 with no explicit sampling seed. Facts differ across context buckets, so compare configurations within each bucket and avoid a pure same-task context-length causality claim. Background records are related distractors, not equally necessary facts. CPU fitting tests use a toy tokenizer; actual model-tokenizer preparation remains the owners' responsibility. Tuning data is separate from the unconsumed held-out suite. Final engine/configuration promotion requires the recorded runtime results and independent required feature/capacity gates.
